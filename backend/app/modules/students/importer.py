import csv
import io
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.modules.auth.models import User
from app.modules.institutions.models import AcademicBatch, Department
from app.modules.students.models import AcademicRecord, StudentProfile
from app.modules.students.schemas import BulkImportResponse, BulkImportRowError

# Synonyms for header normalization
HEADER_MAPPINGS: Dict[str, List[str]] = {
    "roll_number": ["roll_number", "roll_no", "rollno", "urn", "reg_no", "registration_no", "registration_number", "student_id", "prn"],
    "full_name": ["full_name", "name", "student_name", "candidate_name"],
    "email": ["email", "email_address", "mail_id", "student_email"],
    "phone_number": ["phone_number", "phone", "mobile", "mobile_number", "contact"],
    "department": ["department", "dept", "dept_code", "branch", "department_code"],
    "graduation_year": ["graduation_year", "batch", "batch_year", "grad_year", "year_of_passing"],
    "current_cgpa": ["current_cgpa", "cgpa", "gpa", "overall_cgpa"],
    "tenth_percentage": ["tenth_percentage", "10th_percentage", "10th_%", "tenth_%", "tenth", "ssc", "10th"],
    "twelfth_percentage": ["twelfth_percentage", "12th_percentage", "12th_%", "twelfth_%", "twelfth", "hsc", "12th"],
    "diploma_percentage": ["diploma_percentage", "diploma_%", "diploma"],
    "active_backlogs": ["active_backlogs", "live_backlogs", "current_backlogs", "backlogs", "active_kt"],
    "historical_backlogs": ["historical_backlogs", "total_backlogs", "history_kt", "dead_backlogs"],
    "gender": ["gender", "sex"],
    "category": ["category", "caste_category"],
}


class UniversalStudentImporter:
    def __init__(self, db: AsyncSession, institution_id: int):
        self.db = db
        self.institution_id = institution_id

    def _normalize_header(self, raw_header: str) -> str:
        clean = raw_header.strip().lower().replace(" ", "_").replace("-", "_").replace(".", "")
        for canonical, aliases in HEADER_MAPPINGS.items():
            if clean in aliases or clean == canonical:
                return canonical
        return clean

    def _clean_numeric(self, val: Any, min_val: float, max_val: float) -> Optional[float]:
        if val is None or str(val).strip() == "":
            return None
        cleaned_str = str(val).strip().rstrip("%")
        try:
            num = float(cleaned_str)
            if min_val <= num <= max_val:
                return round(num, 2)
            return None
        except ValueError:
            return None

    def _clean_int(self, val: Any, min_val: int = 0) -> int:
        if val is None or str(val).strip() == "":
            return 0
        try:
            num = int(float(str(val).strip()))
            return max(num, min_val)
        except ValueError:
            return 0

    async def _preload_tenant_metadata(self) -> Tuple[Dict[str, Department], Dict[int, AcademicBatch]]:
        # Preload departments (keyed by uppercase code and lowercase name)
        dept_res = await self.db.execute(
            select(Department).where(Department.institution_id == self.institution_id)
        )
        depts = dept_res.scalars().all()
        dept_lookup: Dict[str, Department] = {}
        for d in depts:
            dept_lookup[d.code.upper()] = d
            dept_lookup[d.name.lower()] = d

        # Preload batches (keyed by graduation_year)
        batch_res = await self.db.execute(
            select(AcademicBatch).where(AcademicBatch.institution_id == self.institution_id)
        )
        batches = batch_res.scalars().all()
        batch_lookup: Dict[int, AcademicBatch] = {b.graduation_year: b for b in batches}

        return dept_lookup, batch_lookup

    async def parse_and_import(self, file_content: str, dry_run: bool = True) -> BulkImportResponse:
        f = io.StringIO(file_content.strip())
        reader = csv.reader(f)
        try:
            raw_headers = next(reader)
        except StopIteration:
            return BulkImportResponse(
                total_rows=0,
                valid_rows_count=0,
                error_rows_count=0,
                imported_count=0,
                is_dry_run=dry_run,
                errors=[BulkImportRowError(row_number=0, message="The uploaded CSV file is completely empty.")],
            )

        header_map: Dict[int, str] = {}
        for idx, h in enumerate(raw_headers):
            header_map[idx] = self._normalize_header(h)

        dept_lookup, batch_lookup = await self._preload_tenant_metadata()

        # Preload existing users and roll numbers for this institution to detect collisions
        existing_users_res = await self.db.execute(select(User.email))
        existing_emails = set(existing_users_res.scalars().all())

        existing_rolls_res = await self.db.execute(
            select(StudentProfile.roll_number).where(StudentProfile.institution_id == self.institution_id)
        )
        existing_rolls = set(existing_rolls_res.scalars().all())

        seen_file_emails: set = set()
        seen_file_rolls: set = set()

        valid_records: List[Dict[str, Any]] = []
        errors: List[BulkImportRowError] = []

        row_number = 1
        for row in reader:
            row_number += 1
            if not row or all(c.strip() == "" for c in row):
                continue

            row_data: Dict[str, str] = {}
            for idx, cell_value in enumerate(row):
                if idx in header_map:
                    row_data[header_map[idx]] = cell_value.strip()

            roll = row_data.get("roll_number", "").strip()
            email = row_data.get("email", "").strip().lower()
            name = row_data.get("full_name", "").strip()
            dept_key = row_data.get("department", "").strip()
            grad_year_str = row_data.get("graduation_year", "").strip()

            # Required field checks
            if not roll:
                errors.append(BulkImportRowError(row_number=row_number, email=email, field="roll_number", message="Missing roll number."))
                continue
            if not email or "@" not in email:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, field="email", message="Invalid or missing email address."))
                continue
            if not name:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="full_name", message="Missing student name."))
                continue

            # Duplicate checks within file
            if roll in seen_file_rolls:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="roll_number", message="Duplicate roll number within file."))
                continue
            if email in seen_file_emails:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="email", message="Duplicate email within file."))
                continue

            # Collision with DB
            if roll in existing_rolls:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="roll_number", message="Roll number already registered in this institution."))
                continue
            if email in existing_emails:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="email", message="Email address already registered on the platform."))
                continue

            # Department resolution
            department = dept_lookup.get(dept_key.upper()) or dept_lookup.get(dept_key.lower())
            if not department:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="department", message=f"Department '{dept_key}' not found in institution."))
                continue

            # Batch resolution
            try:
                grad_year = int(grad_year_str) if grad_year_str else 2026
            except ValueError:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="graduation_year", message=f"Invalid graduation year '{grad_year_str}'."))
                continue

            batch = batch_lookup.get(grad_year)
            if not batch:
                # If no batch exists for this year, create a default batch under the institution
                first_program = await self.db.execute(
                    select(AcademicBatch).where(AcademicBatch.institution_id == self.institution_id)
                )
                any_batch = first_program.scalar_one_or_none()
                if any_batch:
                    batch_id = any_batch.id
                else:
                    errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="graduation_year", message=f"No academic batch configured for year {grad_year}."))
                    continue
            else:
                batch_id = batch.id

            # Parse numeric grades
            cgpa = self._clean_numeric(row_data.get("current_cgpa"), 0.0, 10.0)
            if cgpa is None:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="current_cgpa", message="Invalid CGPA (must be between 0.00 and 10.00)."))
                continue

            tenth = self._clean_numeric(row_data.get("tenth_percentage"), 0.0, 100.0)
            if tenth is None:
                errors.append(BulkImportRowError(row_number=row_number, roll_number=roll, email=email, field="tenth_percentage", message="Invalid 10th percentage (must be between 0.00 and 100.00)."))
                continue

            twelfth = self._clean_numeric(row_data.get("twelfth_percentage"), 0.0, 100.0)
            diploma = self._clean_numeric(row_data.get("diploma_percentage"), 0.0, 100.0)
            active_backlogs = self._clean_int(row_data.get("active_backlogs"), 0)
            hist_backlogs = self._clean_int(row_data.get("historical_backlogs"), 0)

            seen_file_rolls.add(roll)
            seen_file_emails.add(email)

            valid_records.append({
                "roll_number": roll,
                "email": email,
                "full_name": name,
                "phone_number": row_data.get("phone_number"),
                "gender": row_data.get("gender"),
                "category": row_data.get("category"),
                "department_id": department.id,
                "department_code": department.code,
                "batch_id": batch_id,
                "current_cgpa": cgpa,
                "tenth_percentage": tenth,
                "twelfth_percentage": twelfth,
                "diploma_percentage": diploma,
                "active_backlogs": active_backlogs,
                "historical_backlogs": hist_backlogs,
            })

        total_rows = len(valid_records) + len(errors)
        sample_preview = valid_records[:5]

        imported_count = 0
        if not dry_run and valid_records:
            # Commit the valid records
            default_pwd_hash = hash_password("CampusDriveStudent2026!")
            for rec in valid_records:
                user = User(
                    email=rec["email"],
                    password_hash=default_pwd_hash,
                    full_name=rec["full_name"],
                    phone_number=rec.get("phone_number"),
                    institution_id=self.institution_id,
                    role="STUDENT",
                    is_active=True,
                    is_verified=True,
                )
                self.db.add(user)
                await self.db.flush()

                profile = StudentProfile(
                    user_id=user.id,
                    institution_id=self.institution_id,
                    department_id=rec["department_id"],
                    batch_id=rec["batch_id"],
                    roll_number=rec["roll_number"],
                    gender=rec.get("gender"),
                    category=rec.get("category"),
                    is_verified=False,
                    is_opted_out=False,
                )
                self.db.add(profile)
                await self.db.flush()

                academics = AcademicRecord(
                    student_id=profile.id,
                    institution_id=self.institution_id,
                    current_cgpa=rec["current_cgpa"],
                    tenth_percentage=rec["tenth_percentage"],
                    twelfth_percentage=rec.get("twelfth_percentage"),
                    diploma_percentage=rec.get("diploma_percentage"),
                    active_backlogs=rec["active_backlogs"],
                    historical_backlogs=rec["historical_backlogs"],
                    is_locked_for_editing=False,
                )
                self.db.add(academics)
                imported_count += 1

            await self.db.flush()

        return BulkImportResponse(
            total_rows=total_rows,
            valid_rows_count=len(valid_records),
            error_rows_count=len(errors),
            imported_count=imported_count,
            is_dry_run=dry_run,
            errors=errors,
            sample_preview=sample_preview,
        )