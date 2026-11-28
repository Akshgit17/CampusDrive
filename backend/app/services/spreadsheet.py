import csv
import hashlib
import io
import os
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.storage import get_storage_provider
from app.modules.applications.models import Application, ApplicationStageHistory
from app.modules.companies.models import Company
from app.modules.drives.models import PlacementDrive
from app.modules.institutions.models import Institution
from app.modules.imports.models import ImportBatch
from app.modules.offers.models import Offer
from app.modules.rounds.models import CandidateRoundResult, RecruitmentRound
from app.modules.students.models import StudentDocument, StudentProfile


def sanitize_filename(name: str) -> str:
    clean = re.sub(r"[^\w\.\-]", "_", name.strip())
    return clean or "document"


def escape_formula(value: Any) -> str:
    """Escapes leading =, +, -, @ to prevent spreadsheet formula injection."""
    if value is None:
        return ""
    val_str = str(value).strip()
    if val_str and val_str[0] in ("=", "+", "-", "@"):
        return "'" + val_str
    return val_str


COMPANY_SHEET_MAPPINGS: Dict[str, List[str]] = {
    "roll_number": [
        "roll_number",
        "roll_no",
        "rollno",
        "urn",
        "reg_no",
        "registration_no",
        "registration_number",
        "student_id",
        "prn",
        "candidate_id",
        "enrollment_number",
        "enrollment_no",
    ],
    "status": ["status", "result", "decision", "round_status", "outcome", "verdict"],
    "score": ["score", "marks", "points", "grade", "percentage"],
    "ctc": ["ctc", "salary", "package", "annual_ctc", "total_ctc"],
    "joining_date": ["joining_date", "doj", "date_of_joining", "joining"],
    "position": ["position", "role", "designation", "job_title", "profile"],
}


class SpreadsheetService:
    @staticmethod
    def read_sheet_rows(file_bytes: bytes, filename: str) -> List[List[Any]]:
        lower_name = filename.lower()
        if lower_name.endswith(".xlsm"):
            raise BadRequestException("Macro-enabled spreadsheets (.xlsm) are strictly rejected for security.")

        if lower_name.endswith(".csv"):
            try:
                text_content = file_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                text_content = file_bytes.decode("latin-1")
            reader = csv.reader(io.StringIO(text_content))
            return [row for row in reader if any(cell.strip() for cell in row)]

        elif lower_name.endswith((".xlsx", ".xls")):
            wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
            sheet = wb.active
            rows: List[List[Any]] = []
            for row in sheet.iter_rows(values_only=True):
                if any(cell is not None and str(cell).strip() != "" for cell in row):
                    rows.append([str(c).strip() if c is not None else "" for c in row])
            return rows

        else:
            raise BadRequestException("Unsupported file type. Please upload a .csv or .xlsx file.")

    @staticmethod
    def normalize_header(raw_header: str) -> str:
        clean = raw_header.strip().lower().replace(" ", "_").replace("-", "_").replace(".", "")
        for canonical, aliases in COMPANY_SHEET_MAPPINGS.items():
            if clean in aliases or clean == canonical:
                return canonical
        return clean

    @classmethod
    async def export_drive_applicants_csv(
        cls, db: AsyncSession, drive_id: int, institution_id: int
    ) -> Tuple[bytes, str]:
        # Fetch drive
        drive_res = await db.execute(
            select(PlacementDrive).where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = drive_res.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # Fetch applications with students
        stmt = (
            select(Application)
            .where(Application.drive_id == drive_id)
            .options(
                selectinload(Application.student).selectinload(StudentProfile.user),
                selectinload(Application.student).selectinload(StudentProfile.department),
                selectinload(Application.student).selectinload(StudentProfile.batch),
                selectinload(Application.student).selectinload(StudentProfile.academic_record),
                selectinload(Application.resume),
            )
            .order_by(Application.created_at.asc())
        )
        res = await db.execute(stmt)
        apps = res.scalars().all()

        output = io.StringIO()
        writer = csv.writer(output)

        headers = [
            "Roll Number",
            "Full Name",
            "Email",
            "Phone Number",
            "Department",
            "Graduation Year",
            "CGPA",
            "10th %",
            "12th %",
            "Active Backlogs",
            "Application Status",
            "Applied At",
            "Resume Submitted",
        ]
        writer.writerow(headers)

        for app in apps:
            student = app.student
            user = student.user if student else None
            ar = student.academic_record if student else None
            dept = student.department.name if (student and student.department) else ""
            batch = student.batch.graduation_year if (student and student.batch) else ""
            cgpa = ar.current_cgpa if ar else ""
            tenth = ar.tenth_percentage if ar else ""
            twelfth = ar.twelfth_percentage if ar else ""
            backlogs = ar.active_backlogs if ar else 0
            resume_name = app.resume.title if app.resume else ""

            row = [
                escape_formula(student.roll_number if student else ""),
                escape_formula(user.full_name if user else ""),
                escape_formula(user.email if user else ""),
                escape_formula(user.phone_number if user else ""),
                escape_formula(dept),
                escape_formula(batch),
                escape_formula(cgpa),
                escape_formula(tenth),
                escape_formula(twelfth),
                escape_formula(backlogs),
                escape_formula(app.status),
                escape_formula(app.applied_at.strftime("%Y-%m-%d %H:%M:%S") if app.applied_at else ""),
                escape_formula(resume_name),
            ]
            writer.writerow(row)

        content = output.getvalue().encode("utf-8-sig")
        clean_code = sanitize_filename(drive.drive_code)
        filename = f"{clean_code}_applicants_{datetime.now().strftime('%Y%m%d')}.csv"
        return content, filename

    @classmethod
    async def export_drive_resumes_zip(
        cls,
        db: AsyncSession,
        drive_id: int,
        institution_id: int,
        status_filter: Optional[str] = None,
    ) -> Tuple[bytes, str]:
        drive_res = await db.execute(
            select(PlacementDrive).where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = drive_res.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found.")

        query = (
            select(Application)
            .where(Application.drive_id == drive_id)
            .options(
                selectinload(Application.student).selectinload(StudentProfile.user),
                selectinload(Application.resume),
            )
        )
        if status_filter and status_filter.upper() != "ALL":
            query = query.where(Application.status == status_filter.upper())

        res = await db.execute(query)
        apps = res.scalars().all()

        storage = get_storage_provider()
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            added_names = set()
            for app in apps:
                if not app.resume:
                    continue
                try:
                    file_bytes = await storage.get_file_bytes(app.resume.file_path)
                except Exception:
                    continue

                student = app.student
                roll_no = sanitize_filename(student.roll_number if student else f"student_{app.student_id}")
                full_name = sanitize_filename(student.user.full_name if (student and student.user) else "candidate")
                base_name = f"{roll_no}_{full_name}.pdf"

                # Handle duplicate filename collisions
                final_name = base_name
                counter = 1
                while final_name in added_names:
                    final_name = f"{roll_no}_{full_name}_{counter}.pdf"
                    counter += 1
                added_names.add(final_name)

                zip_file.writestr(final_name, file_bytes)

        zip_bytes = zip_buffer.getvalue()
        clean_code = sanitize_filename(drive.drive_code)
        zip_filename = f"{clean_code}_resumes_{datetime.now().strftime('%Y%m%d')}.zip"
        return zip_bytes, zip_filename

    @classmethod
    async def process_company_sheet(
        cls,
        db: AsyncSession,
        institution_id: int,
        drive_id: int,
        uploaded_by_user_id: int,
        file_bytes: bytes,
        filename: str,
        kind: str,  # SHORTLIST, ROUND_RESULT, SELECTION_OFFERS
        round_id: Optional[int] = None,
        dry_run: bool = True,
        apply_valid_only: bool = False,
        unlisted_action: Optional[str] = None,
    ) -> Dict[str, Any]:
        # 1. Verify Drive
        drive_res = await db.execute(
            select(PlacementDrive).where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = drive_res.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # 2. If ROUND_RESULT, verify round
        if kind == "ROUND_RESULT":
            if not round_id:
                raise BadRequestException("A specific round_id is required when uploading round results.")
            r_res = await db.execute(
                select(RecruitmentRound).where(
                    RecruitmentRound.id == round_id,
                    RecruitmentRound.drive_id == drive_id,
                )
            )
            if not r_res.scalars().first():
                raise NotFoundException("Specified recruitment round not found for this drive.")

        # 3. Read sheet rows
        rows = cls.read_sheet_rows(file_bytes, filename)
        if not rows:
            raise BadRequestException("The uploaded spreadsheet is empty.")

        # Determine whether row 0 contains recognized column headers or is pure candidate data
        first_row_normalized = [cls.normalize_header(str(h)) for h in rows[0]]
        has_recognized_header = any(h in COMPANY_SHEET_MAPPINGS for h in first_row_normalized)

        if has_recognized_header and len(rows) > 1:
            raw_headers = rows[0]
            data_rows = rows[1:]
            header_map: Dict[str, int] = {}
            for idx, h in enumerate(raw_headers):
                normalized = cls.normalize_header(str(h))
                if normalized in COMPANY_SHEET_MAPPINGS:
                    header_map[normalized] = idx
            start_row_idx = 2
        else:
            # Headerless sheet (e.g. user just pasted/entered a column of roll numbers)
            data_rows = rows
            header_map = {"roll_number": 0}
            if len(rows[0]) > 1:
                header_map["status"] = 1
            if len(rows[0]) > 2:
                header_map["score"] = 2
            start_row_idx = 1

        if not data_rows:
            raise BadRequestException("The uploaded spreadsheet does not contain any candidate data rows.")

        if "roll_number" not in header_map:
            raise BadRequestException(
                "Required column 'Roll Number' was not found in the spreadsheet headers. "
                "Accepted column names: Roll Number, Roll No, Rollno, URN, Reg No, PRN."
            )

        # 4. Pre-fetch drive applications
        app_stmt = (
            select(Application)
            .where(Application.drive_id == drive_id)
            .options(
                selectinload(Application.student).selectinload(StudentProfile.user),
            )
        )
        res_apps = await db.execute(app_stmt)
        apps_list = res_apps.scalars().all()
        app_by_roll: Dict[str, Application] = {
            app.student.roll_number.strip().upper(): app
            for app in apps_list
            if app.student and app.student.roll_number
        }
        app_by_email: Dict[str, Application] = {
            app.student.user.email.strip().lower(): app
            for app in apps_list
            if app.student and app.student.user and app.student.user.email
        }

        # Pre-fetch all students in this institution to support auto-enrolling external company shortlists
        stud_stmt = (
            select(StudentProfile)
            .where(StudentProfile.institution_id == institution_id)
            .options(
                selectinload(StudentProfile.user),
                selectinload(StudentProfile.documents),
            )
        )
        res_studs = await db.execute(stud_stmt)
        all_students = res_studs.scalars().all()
        stud_by_roll: Dict[str, StudentProfile] = {
            s.roll_number.strip().upper(): s
            for s in all_students
            if s.roll_number
        }
        stud_by_email: Dict[str, StudentProfile] = {
            s.user.email.strip().lower(): s
            for s in all_students
            if s.user and s.user.email
        }

        # 5. Row processing & validation
        valid_items: List[Dict[str, Any]] = []
        skipped_items: List[Dict[str, Any]] = []
        error_items: List[Dict[str, Any]] = []

        now = datetime.now(timezone.utc)
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        for row_idx, row in enumerate(data_rows, start=start_row_idx):
            raw_roll = row[header_map["roll_number"]] if header_map["roll_number"] < len(row) else ""
            clean_roll = str(raw_roll).strip().upper()

            if not clean_roll:
                continue

            app = app_by_roll.get(clean_roll) or (app_by_email.get(clean_roll.lower()) if "@" in clean_roll else None)
            student_profile = None

            if not app:
                student_profile = stud_by_roll.get(clean_roll) or (stud_by_email.get(clean_roll.lower()) if "@" in clean_roll else None)
                if not student_profile:
                    error_items.append({
                        "row": row_idx,
                        "roll_number": clean_roll,
                        "error": f"Student '{clean_roll}' not found in the institution roster or registered applicants.",
                    })
                    continue

            if app and app.status == "WITHDRAWN":
                error_items.append({
                    "row": row_idx,
                    "roll_number": clean_roll,
                    "error": f"Student '{clean_roll}' has withdrawn their application.",
                })
                continue

            candidate_name = ""
            if app and app.student and app.student.user:
                candidate_name = app.student.user.full_name
            elif student_profile and student_profile.user:
                candidate_name = student_profile.user.full_name
            else:
                candidate_name = "Candidate"

            # Parse optional fields
            raw_status = row[header_map["status"]].strip().upper() if "status" in header_map and header_map["status"] < len(row) else ""
            raw_score = row[header_map["score"]].strip() if "score" in header_map and header_map["score"] < len(row) else None
            raw_ctc = row[header_map["ctc"]].strip() if "ctc" in header_map and header_map["ctc"] < len(row) else None

            # Process by kind
            if kind == "SHORTLIST":
                is_failed = raw_status in ["FAIL", "FAILED", "REJECT", "REJECTED"]
                target_status = "REJECTED" if is_failed else "SHORTLISTED"

                if app and app.status == target_status:
                    skipped_items.append({
                        "row": row_idx,
                        "roll_number": clean_roll,
                        "candidate_name": candidate_name,
                        "reason": f"Already in status {target_status}",
                    })
                    continue

                valid_items.append({
                    "row": row_idx,
                    "application_id": app.id if app else None,
                    "student_id": student_profile.id if (not app and student_profile) else None,
                    "roll_number": clean_roll,
                    "candidate_name": candidate_name,
                    "from_status": app.status if app else "NOT_APPLIED",
                    "to_status": target_status,
                })

            elif kind == "ROUND_RESULT":
                result_val = "PASS"
                if raw_status in ["FAIL", "FAILED", "REJECT", "REJECTED"]:
                    result_val = "FAIL"
                elif raw_status in ["ABSENT", "NO_SHOW", "NOSHOW"]:
                    result_val = "ABSENT"

                score_val = None
                if raw_score:
                    try:
                        score_val = float(raw_score)
                    except ValueError:
                        pass

                to_stage = "IN_ASSESSMENT" if result_val == "PASS" else "REJECTED"
                valid_items.append({
                    "row": row_idx,
                    "application_id": app.id if app else None,
                    "student_id": student_profile.id if (not app and student_profile) else None,
                    "roll_number": clean_roll,
                    "candidate_name": candidate_name,
                    "round_id": round_id,
                    "round_result": result_val,
                    "score": score_val,
                    "from_status": app.status if app else "NOT_APPLIED",
                    "to_status": to_stage,
                })

            elif kind == "SELECTION_OFFERS":
                ctc_val = None
                if raw_ctc:
                    try:
                        ctc_val = float(re.sub(r"[^\d\.]", "", raw_ctc))
                    except ValueError:
                        pass

                valid_items.append({
                    "row": row_idx,
                    "application_id": app.id if app else None,
                    "student_id": student_profile.id if (not app and student_profile) else None,
                    "roll_number": clean_roll,
                    "candidate_name": candidate_name,
                    "from_status": app.status if app else "NOT_APPLIED",
                    "to_status": "SELECTED",
                    "ctc": ctc_val,
                })

        # Save ImportBatch record
        storage = get_storage_provider()
        subfolder = f"imports/{institution_id}/{drive_id}"
        storage_path = await storage.save_file(file_bytes, filename, subfolder=subfolder)

        summary = {
            "total_rows": len(data_rows),
            "valid_count": len(valid_items),
            "skipped_count": len(skipped_items),
            "error_count": len(error_items),
            "valid_preview": valid_items[:50],
            "skipped_preview": skipped_items[:20],
            "errors": error_items,
        }

        batch = ImportBatch(
            institution_id=institution_id,
            kind=kind,
            drive_id=drive_id,
            round_id=round_id,
            original_name=filename,
            storage_path=storage_path,
            file_sha256=file_hash,
            column_mapping=header_map,
            summary=summary,
            status="COMMITTED" if not dry_run else "PREVIEWED",
            uploaded_by_user_id=uploaded_by_user_id,
            committed_at=now if not dry_run else None,
        )
        db.add(batch)
        await db.flush()

        if dry_run:
            await db.commit()
            return {
                "batch_id": batch.id,
                "status": "PREVIEWED",
                "is_dry_run": True,
                "summary": summary,
            }

        # Apply commit
        if error_items and not apply_valid_only:
            await db.rollback()
            raise BadRequestException(
                f"Import aborted: {len(error_items)} invalid rows found. "
                "Enable 'Apply Valid Rows Only' to skip errors, or correct the sheet and re-upload."
            )

        for item in valid_items:
            app = None
            if item.get("application_id"):
                app = await db.get(Application, item["application_id"])
            elif item.get("student_id"):
                # Auto-enroll student into this drive
                student_id = item["student_id"]
                stud = stud_by_roll.get(item["roll_number"]) or (stud_by_email.get(item["roll_number"].lower()) if "@" in item["roll_number"] else None)
                # Locate resume or create placeholder
                resume_id = None
                if stud and stud.documents:
                    for d in stud.documents:
                        if d.document_type == "RESUME":
                            resume_id = d.id
                            break
                    if not resume_id and stud.documents:
                        resume_id = stud.documents[0].id
                if not resume_id:
                    # Create document placeholder
                    doc = StudentDocument(
                        student_id=student_id,
                        institution_id=institution_id,
                        document_type="RESUME",
                        title=f"{item['roll_number']}_resume.pdf",
                        file_path=f"resumes/auto_{student_id}.pdf",
                        file_size_bytes=1024,
                        mime_type="application/pdf",
                    )
                    db.add(doc)
                    await db.flush()
                    resume_id = doc.id

                app = Application(
                    drive_id=drive_id,
                    student_id=student_id,
                    resume_document_id=resume_id,
                    status=item["to_status"],
                    source="COMPANY_SHORTLIST",
                )
                db.add(app)
                await db.flush()
                item["application_id"] = app.id

            if not app:
                continue

            old_status = app.status
            new_status = item["to_status"]
            app.status = new_status

            # History entry
            history = ApplicationStageHistory(
                application_id=app.id,
                from_stage=old_status,
                to_stage=new_status,
                changed_by_user_id=uploaded_by_user_id,
                source="SHEET_IMPORT",
                import_batch_id=batch.id,
                notes=f"Applied via company {kind} sheet import (Batch #{batch.id})",
            )
            db.add(history)

            # Record round result if ROUND_RESULT
            if kind == "ROUND_RESULT" and "round_id" in item and item["round_id"]:
                mapped_result = "PASSED" if item["round_result"] == "PASS" else ("FAILED" if item["round_result"] == "FAIL" else "ABSENT")
                # Check existing result
                r_stmt = select(CandidateRoundResult).where(
                    CandidateRoundResult.round_id == item["round_id"],
                    CandidateRoundResult.application_id == app.id,
                )
                r_existing = (await db.execute(r_stmt)).scalars().first()
                if r_existing:
                    r_existing.result_status = mapped_result
                    r_existing.score = item["score"]
                else:
                    new_r = CandidateRoundResult(
                        round_id=item["round_id"],
                        application_id=app.id,
                        result_status=mapped_result,
                        score=item["score"],
                    )
                    db.add(new_r)

            # Record offer if SELECTION_OFFERS and CTC provided
            if kind == "SELECTION_OFFERS" and item.get("ctc"):
                off = Offer(
                    institution_id=institution_id,
                    application_id=app.id,
                    ctc=item["ctc"],
                    status="ISSUED",
                    import_batch_id=batch.id,
                )
                db.add(off)

        # Handle unlisted candidates if unlisted_action == "MARK_FAILED" for round results
        if kind == "ROUND_RESULT" and round_id and unlisted_action == "MARK_FAILED" and not dry_run:
            processed_app_ids = {item["application_id"] for item in valid_items if item.get("application_id")}
            unlisted_apps = [
                a for a in apps_list
                if a.id not in processed_app_ids and a.status not in ["REJECTED", "WITHDRAWN"]
            ]
            for u_app in unlisted_apps:
                old_status = u_app.status
                u_app.status = "REJECTED"
                r_stmt = select(CandidateRoundResult).where(
                    CandidateRoundResult.round_id == round_id,
                    CandidateRoundResult.application_id == u_app.id,
                )
                r_existing = (await db.execute(r_stmt)).scalars().first()
                if r_existing:
                    r_existing.result_status = "FAILED"
                else:
                    new_r = CandidateRoundResult(
                        round_id=round_id,
                        application_id=u_app.id,
                        result_status="FAILED",
                    )
                    db.add(new_r)

                history = ApplicationStageHistory(
                    application_id=u_app.id,
                    from_stage=old_status,
                    to_stage="REJECTED",
                    changed_by_user_id=uploaded_by_user_id,
                    source="SHEET_IMPORT",
                    import_batch_id=batch.id,
                    notes="Eliminated in Round result import (unlisted in passed candidates list)",
                )
                db.add(history)

            summary["unlisted_failed_count"] = len(unlisted_apps)

        await db.commit()
        return {
            "batch_id": batch.id,
            "status": "COMMITTED",
            "is_dry_run": False,
            "summary": summary,
        }
