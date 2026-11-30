from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, ConflictException, ForbiddenException, NotFoundException
from app.core.storage import get_storage_provider
from app.modules.auth.models import User
from app.modules.companies.models import Company, CompanyMembership, InstitutionCompanyRelationship
from app.modules.drives.models import (
    DriveDocument,
    DriveEligibleBatch,
    DriveRecruiter,
    JobPosition,
    PlacementDrive,
)
from app.modules.drives.schemas import (
    DriveRecruiterAssignmentRequest,
    PlacementDriveCreate,
    PlacementDriveUpdate,
)
from app.modules.institutions.models import AcademicBatch, DegreeProgram, Department


class PlacementDriveService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_drive(
        self, institution_id: int, created_by_user_id: int, payload: PlacementDriveCreate
    ) -> PlacementDrive:
        # 1. Verify company is institution-owned or has approved partnership
        comp_res = await self.db.execute(
            select(Company).where(Company.id == payload.company_id)
        )
        comp = comp_res.scalar_one_or_none()
        if not comp:
            raise BadRequestException("Company not found.")

        if comp.institution_id != institution_id:
            rel_res = await self.db.execute(
                select(InstitutionCompanyRelationship).where(
                    InstitutionCompanyRelationship.institution_id == institution_id,
                    InstitutionCompanyRelationship.company_id == payload.company_id,
                    InstitutionCompanyRelationship.partnership_status == "APPROVED",
                )
            )
            if not rel_res.scalar_one_or_none():
                raise BadRequestException(
                    "Company does not have an approved partnership with this institution.",
                    code="UNAPPROVED_COMPANY_PARTNERSHIP",
                )

        # 2. Check drive_code uniqueness within institution
        existing_res = await self.db.execute(
            select(PlacementDrive).where(
                PlacementDrive.institution_id == institution_id,
                PlacementDrive.drive_code == payload.drive_code.strip().upper(),
            )
        )
        if existing_res.scalar_one_or_none():
            raise ConflictException(
                f"Drive code '{payload.drive_code.upper()}' already exists in this institution."
            )

        # 3. Verify eligible batch IDs belong to institution
        found_batches = []
        if payload.eligible_batch_ids:
            batch_res = await self.db.execute(
                select(AcademicBatch).where(
                    AcademicBatch.institution_id == institution_id,
                    AcademicBatch.id.in_(payload.eligible_batch_ids),
                )
            )
            found_batches = list(batch_res.scalars().all())
            if len(found_batches) != len(payload.eligible_batch_ids):
                raise BadRequestException("One or more specified academic batches do not exist in this institution.")
        else:
            batch_res = await self.db.execute(
                select(AcademicBatch).where(
                    AcademicBatch.institution_id == institution_id,
                    AcademicBatch.is_placement_active == True,
                )
            )
            found_batches = list(batch_res.scalars().all())
            if not found_batches:
                # Auto-provision a default department, program, and batch for institutions without setup
                dept_res = await self.db.execute(
                    select(Department).where(Department.institution_id == institution_id)
                )
                dept = dept_res.scalars().first()
                if not dept:
                    dept = Department(
                        institution_id=institution_id,
                        name="Engineering & Technology",
                        code="ENG",
                        is_active=True,
                    )
                    self.db.add(dept)
                    await self.db.flush()

                prog_res = await self.db.execute(
                    select(DegreeProgram).where(
                        DegreeProgram.institution_id == institution_id,
                        DegreeProgram.department_id == dept.id,
                    )
                )
                prog = prog_res.scalars().first()
                if not prog:
                    prog = DegreeProgram(
                        institution_id=institution_id,
                        department_id=dept.id,
                        name="Bachelor of Technology",
                        graduation_level="UNDERGRADUATE",
                        duration_years=4,
                    )
                    self.db.add(prog)
                    await self.db.flush()

                batch = AcademicBatch(
                    institution_id=institution_id,
                    degree_program_id=prog.id,
                    graduation_year=2026,
                    batch_name="Class of 2026",
                    is_placement_active=True,
                )
                self.db.add(batch)
                await self.db.flush()
                found_batches = [batch]

        # 4. Create PlacementDrive in DRAFT state
        drive = PlacementDrive(
            institution_id=institution_id,
            company_id=payload.company_id,
            title=payload.title.strip(),
            subtitle=payload.subtitle or "CAMPUS DRIVE",
            drive_code=payload.drive_code.strip().upper(),
            drive_mode=payload.drive_mode or "ON_CAMPUS",
            status="DRAFT",
            employment_type=payload.employment_type,
            job_locations=payload.job_locations or ["On-Campus"],
            total_vacancies=payload.total_vacancies,
            application_deadline=payload.application_deadline,
            registration_deadline=payload.registration_deadline or payload.application_deadline,
            withdrawal_deadline=payload.withdrawal_deadline or payload.application_deadline,
            drive_date=payload.drive_date,
            company_overview=payload.company_overview,
            selection_process=payload.selection_process,
            bond_required=payload.bond_required,
            bond_status_text=payload.bond_status_text or ("YES" if payload.bond_required else "NO"),
            bond_duration_months=payload.bond_duration_months,
            bond_duration_text=payload.bond_duration_text,
            bond_amount=payload.bond_amount,
            bond_amount_text=payload.bond_amount_text,
            bond_details=payload.bond_details,
            other_terms=payload.other_terms,
            min_tenth_percentage=payload.min_tenth_percentage,
            min_twelfth_percentage=payload.min_twelfth_percentage,
            min_cgpa=payload.min_cgpa,
            max_active_backlogs=payload.max_active_backlogs,
            created_by_user_id=created_by_user_id,
        )
        self.db.add(drive)
        await self.db.flush()

        # 5. Create Job Positions
        if payload.positions:
            for pos_data in payload.positions:
                pos = JobPosition(
                    drive_id=drive.id,
                    role_title=pos_data.role_title.strip(),
                    description=pos_data.description.strip(),
                    job_type=pos_data.job_type or "FULL_TIME",
                    employment_type_label=pos_data.employment_type_label or ("Full Time" if (pos_data.job_type == "FULL_TIME") else pos_data.job_type),
                    location=pos_data.location or (payload.job_locations[0] if payload.job_locations else "On-Campus"),
                    base_salary=pos_data.base_salary,
                    variable_salary=pos_data.variable_salary,
                    stocks_value=pos_data.stocks_value,
                    total_ctc=pos_data.total_ctc,
                    ctc_min=pos_data.ctc_min,
                    ctc_max=pos_data.ctc_max,
                    ctc_display=pos_data.ctc_display,
                    stipend_per_month=pos_data.stipend_per_month,
                    joining_date_text=pos_data.joining_date_text,
                    openings=pos_data.openings,
                    required_skills=pos_data.required_skills or [],
                    salary_annexure=pos_data.salary_annexure,
                    tier_classification=pos_data.tier_classification,
                    bond_details=pos_data.bond_details,
                )
                self.db.add(pos)
        else:
            default_pos = JobPosition(
                drive_id=drive.id,
                role_title=payload.title.strip(),
                description=f"Campus recruitment position for {payload.title}",
                job_type="FULL_TIME",
                employment_type_label="Full Time",
                location=payload.job_locations[0] if payload.job_locations else "On-Campus",
                total_ctc=12.0,
                tier_classification="REGULAR",
            )
            self.db.add(default_pos)

        # 6. Create Eligible Batch associations
        for b in found_batches:
            assoc = DriveEligibleBatch(drive_id=drive.id, batch_id=b.id)
            self.db.add(assoc)

        # 7. Auto-provision Eligibility Rule AST from cutoffs if provided
        conditions = []
        if payload.min_tenth_percentage is not None:
            conditions.append({"field": "tenth_percentage", "operator": "gte", "value": float(payload.min_tenth_percentage)})
        if payload.min_twelfth_percentage is not None:
            conditions.append({"field": "twelfth_percentage", "operator": "gte", "value": float(payload.min_twelfth_percentage)})
        if payload.min_cgpa is not None:
            conditions.append({"field": "current_cgpa", "operator": "gte", "value": float(payload.min_cgpa)})
        if payload.max_active_backlogs is not None:
            conditions.append({"field": "active_backlogs", "operator": "lte", "value": int(payload.max_active_backlogs)})

        if conditions:
            from app.modules.eligibility.models import EligibilityRule, EligibilityRuleVersion
            rule = EligibilityRule(
                drive_id=drive.id,
                institution_id=institution_id,
                name=f"Eligibility Rule - {drive.title}",
                active_version_number=1,
            )
            self.db.add(rule)
            await self.db.flush()

            ver = EligibilityRuleVersion(
                rule_id=rule.id,
                version_number=1,
                rule_ast={"type": "AND", "conditions": conditions},
                created_by_user_id=created_by_user_id,
            )
            self.db.add(ver)

        await self.db.flush()
        return await self.get_drive_by_id(drive.id, institution_id)  # type: ignore

    async def get_drive_by_id(self, drive_id: int, institution_id: int) -> Optional[PlacementDrive]:
        res = await self.db.execute(
            select(PlacementDrive)
            .options(
                selectinload(PlacementDrive.company),
                selectinload(PlacementDrive.job_positions),
                selectinload(PlacementDrive.documents),
                selectinload(PlacementDrive.eligible_batches).selectinload(DriveEligibleBatch.batch),
                selectinload(PlacementDrive.recruiters).selectinload(DriveRecruiter.recruiter),
            )
            .where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = res.scalar_one_or_none()
        if drive:
            now = datetime.now(timezone.utc)
            dl = drive.registration_deadline or drive.application_deadline
            if dl:
                if dl.tzinfo is None:
                    dl = dl.replace(tzinfo=timezone.utc)
                if dl < now and drive.status == "PUBLISHED":
                    drive.status = "REGISTRATION_CLOSED"
                    await self.db.commit()
        return drive

    async def upload_drive_document(
        self,
        institution_id: int,
        drive_id: int,
        uploaded_by_user_id: int,
        title: str,
        document_kind: str,
        filename: str,
        file_bytes: bytes,
    ) -> DriveDocument:
        drive = await self.get_drive_by_id(drive_id, institution_id)
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # PDF validation: check signature %PDF-
        if not file_bytes.startswith(b"%PDF-"):
            raise BadRequestException("Invalid file format. Drive documents must be valid PDF files.")

        if len(file_bytes) > 10 * 1024 * 1024:
            raise BadRequestException("File size exceeds 10 MB limit.")

        storage = get_storage_provider()
        subfolder = f"drives/{institution_id}/{drive_id}"
        file_path = await storage.save_file(file_bytes, filename, subfolder=subfolder)

        doc = DriveDocument(
            institution_id=institution_id,
            drive_id=drive_id,
            document_kind=document_kind,
            title=title.strip() if title else filename,
            file_path=file_path,
            file_name=filename,
            file_size_bytes=len(file_bytes),
            uploaded_by_user_id=uploaded_by_user_id,
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        return doc

    async def list_drive_documents(self, institution_id: int, drive_id: int) -> List[DriveDocument]:
        res = await self.db.execute(
            select(DriveDocument).where(
                DriveDocument.drive_id == drive_id,
                DriveDocument.institution_id == institution_id,
            ).order_by(DriveDocument.created_at.desc())
        )
        return list(res.scalars().all())

    async def get_drive_document(self, institution_id: int, drive_id: int, document_id: int) -> DriveDocument:
        res = await self.db.execute(
            select(DriveDocument).where(
                DriveDocument.id == document_id,
                DriveDocument.drive_id == drive_id,
                DriveDocument.institution_id == institution_id,
            )
        )
        doc = res.scalars().first()
        if not doc:
            raise NotFoundException("Drive document not found.")
        return doc

    async def delete_drive_document(self, institution_id: int, drive_id: int, document_id: int) -> bool:
        doc = await self.get_drive_document(institution_id, drive_id, document_id)
        await self.db.delete(doc)
        await self.db.commit()
        return True

    async def update_drive(
        self, drive_id: int, institution_id: int, payload: PlacementDriveUpdate
    ) -> PlacementDrive:
        drive = await self.get_drive_by_id(drive_id, institution_id)
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # TPO authority: Can modify drive specifications in any state
        update_dict = payload.model_dump(
            exclude_unset=True,
            exclude={"eligible_batch_ids", "positions"}
        )
        for k, v in update_dict.items():
            setattr(drive, k, v)

        # Handle deadline synchronization
        now = datetime.now(timezone.utc)
        if payload.application_deadline and not payload.registration_deadline:
            drive.registration_deadline = payload.application_deadline
        elif payload.registration_deadline and not payload.application_deadline:
            drive.application_deadline = payload.registration_deadline

        # If registration deadline was extended into the future and drive was closed, reopen it
        if drive.registration_deadline:
            reg_dl = drive.registration_deadline
            if reg_dl.tzinfo is None:
                reg_dl = reg_dl.replace(tzinfo=timezone.utc)
            if reg_dl > now and drive.status == "REGISTRATION_CLOSED":
                drive.status = "PUBLISHED"

        drive.details_updated_at = now

        # Update Job Positions if provided
        if payload.positions is not None:
            existing_pos_map = {p.id: p for p in (drive.job_positions or [])}
            kept_pos_ids = set()

            for pos_in in payload.positions:
                if pos_in.id and pos_in.id in existing_pos_map:
                    # Update existing position
                    pos_obj = existing_pos_map[pos_in.id]
                    pos_dict = pos_in.model_dump(exclude_unset=True, exclude={"id"})
                    for pk, pv in pos_dict.items():
                        setattr(pos_obj, pk, pv)
                    kept_pos_ids.add(pos_obj.id)
                else:
                    # New position
                    new_pos = JobPosition(
                        drive_id=drive.id,
                        role_title=pos_in.role_title.strip(),
                        description=pos_in.description.strip() if pos_in.description else "Standard specifications.",
                        job_type=pos_in.job_type or "FULL_TIME",
                        employment_type_label=pos_in.employment_type_label or ("Full Time" if pos_in.job_type == "FULL_TIME" else pos_in.job_type),
                        location=pos_in.location or (drive.job_locations[0] if drive.job_locations else "On-Campus"),
                        base_salary=pos_in.base_salary,
                        variable_salary=pos_in.variable_salary,
                        stocks_value=pos_in.stocks_value,
                        total_ctc=pos_in.total_ctc or 0.0,
                        ctc_min=pos_in.ctc_min,
                        ctc_max=pos_in.ctc_max,
                        ctc_display=pos_in.ctc_display,
                        stipend_per_month=pos_in.stipend_per_month,
                        joining_date_text=pos_in.joining_date_text,
                        openings=pos_in.openings,
                        required_skills=pos_in.required_skills or [],
                        salary_annexure=pos_in.salary_annexure,
                        tier_classification=pos_in.tier_classification or "REGULAR",
                        bond_details=pos_in.bond_details,
                    )
                    self.db.add(new_pos)

            # Clean up positions that were removed
            for p_id, p_obj in existing_pos_map.items():
                if p_id not in kept_pos_ids:
                    await self.db.delete(p_obj)

        if payload.eligible_batch_ids is not None:
            # Replace eligible batches
            for old_assoc in list(drive.eligible_batches or []):
                await self.db.delete(old_assoc)

            batch_res = await self.db.execute(
                select(AcademicBatch).where(
                    AcademicBatch.institution_id == institution_id,
                    AcademicBatch.id.in_(payload.eligible_batch_ids),
                )
            )
            for b in batch_res.scalars().all():
                new_assoc = DriveEligibleBatch(drive_id=drive.id, batch_id=b.id)
                self.db.add(new_assoc)

        # Sync Eligibility Rule AST if cutoffs are set
        conditions = []
        if drive.min_tenth_percentage is not None:
            conditions.append({"field": "tenth_percentage", "operator": "gte", "value": float(drive.min_tenth_percentage)})
        if drive.min_twelfth_percentage is not None:
            conditions.append({"field": "twelfth_percentage", "operator": "gte", "value": float(drive.min_twelfth_percentage)})
        if drive.min_cgpa is not None:
            conditions.append({"field": "current_cgpa", "operator": "gte", "value": float(drive.min_cgpa)})
        if drive.max_active_backlogs is not None:
            conditions.append({"field": "active_backlogs", "operator": "lte", "value": int(drive.max_active_backlogs)})

        if conditions:
            from app.modules.eligibility.models import EligibilityRule, EligibilityRuleVersion
            r_res = await self.db.execute(
                select(EligibilityRule)
                .options(selectinload(EligibilityRule.versions))
                .where(EligibilityRule.drive_id == drive.id)
            )
            rule = r_res.scalar_one_or_none()
            if not rule:
                rule = EligibilityRule(
                    drive_id=drive.id,
                    institution_id=institution_id,
                    name=f"Eligibility Rule - {drive.title}",
                    active_version_number=1,
                )
                self.db.add(rule)
                await self.db.flush()
                ver = EligibilityRuleVersion(
                    rule_id=rule.id,
                    version_number=1,
                    rule_ast={"type": "AND", "conditions": conditions},
                    created_by_user_id=drive.created_by_user_id,
                )
                self.db.add(ver)
            else:
                next_ver = rule.active_version_number + 1
                rule.active_version_number = next_ver
                ver = EligibilityRuleVersion(
                    rule_id=rule.id,
                    version_number=next_ver,
                    rule_ast={"type": "AND", "conditions": conditions},
                    created_by_user_id=drive.created_by_user_id,
                )
                self.db.add(ver)

        await self.db.commit()
        return await self.get_drive_by_id(drive.id, institution_id)  # type: ignore

    async def transition_drive_status(
        self, drive_id: int, institution_id: int, action: str, reason: Optional[str] = None
    ) -> PlacementDrive:
        drive = await self.get_drive_by_id(drive_id, institution_id)
        if not drive:
            raise NotFoundException("Placement drive not found.")

        current = drive.status

        if action == "PUBLISH":
            if not drive.job_positions:
                raise BadRequestException("Cannot publish drive with zero job positions.", code="MISSING_POSITIONS")
            if not drive.eligible_batches:
                raise BadRequestException("Cannot publish drive with zero eligible academic batches.", code="MISSING_BATCHES")
            drive.status = "PUBLISHED"

        elif action == "CLOSE_REGISTRATION":
            drive.status = "REGISTRATION_CLOSED"

        elif action == "REOPEN_REGISTRATION":
            drive.status = "PUBLISHED"

        elif action == "START_PROGRESS":
            if current not in ["PUBLISHED", "REGISTRATION_CLOSED"]:
                raise BadRequestException(f"Cannot start drive execution from '{current}' state.", code="INVALID_TRANSITION")
            drive.status = "IN_PROGRESS"

        elif action == "COMPLETE":
            if current not in ["IN_PROGRESS"]:
                raise BadRequestException(f"Cannot complete drive from '{current}' state.", code="INVALID_TRANSITION")
            drive.status = "COMPLETED"

        elif action == "CANCEL":
            if current == "CANCELLED":
                raise BadRequestException("Drive is already cancelled.", code="ALREADY_CANCELLED")
            drive.status = "CANCELLED"

        elif action == "POSTPONE":
            drive.status = "POSTPONED"

        await self.db.commit()
        return drive

    async def assign_recruiter(
        self, drive_id: int, institution_id: int, payload: DriveRecruiterAssignmentRequest
    ) -> DriveRecruiter:
        drive = await self.get_drive_by_id(drive_id, institution_id)
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # Verify recruiter user belongs to the hiring company
        mem_res = await self.db.execute(
            select(CompanyMembership).where(
                CompanyMembership.company_id == drive.company_id,
                CompanyMembership.user_id == payload.recruiter_user_id,
                CompanyMembership.is_active.is_(True),
            )
        )
        if not mem_res.scalar_one_or_none():
            raise BadRequestException(
                "Specified user is not an active recruiter member of this drive's hiring company.",
                code="UNAUTHORIZED_RECRUITER",
            )

        # Check existing assignment
        rec_res = await self.db.execute(
            select(DriveRecruiter).where(
                DriveRecruiter.drive_id == drive.id,
                DriveRecruiter.recruiter_user_id == payload.recruiter_user_id,
            )
        )
        existing = rec_res.scalar_one_or_none()
        if existing:
            existing.can_score_rounds = payload.can_score_rounds
            existing.can_issue_offers = payload.can_issue_offers
            await self.db.flush()
            return existing

        assignment = DriveRecruiter(
            drive_id=drive.id,
            recruiter_user_id=payload.recruiter_user_id,
            can_score_rounds=payload.can_score_rounds,
            can_issue_offers=payload.can_issue_offers,
        )
        self.db.add(assignment)
        await self.db.flush()
        return assignment

    async def list_drives(
        self,
        institution_id: int,
        status_filter: Optional[str] = None,
        company_id: Optional[int] = None,
        batch_id: Optional[int] = None,
        student_view: bool = False,
    ) -> List[PlacementDrive]:
        now = datetime.now(timezone.utc)

        # 1. Auto-close any expired PUBLISHED drives
        await self.db.execute(
            text(
                """
                UPDATE placement_drives
                SET status = 'REGISTRATION_CLOSED'
                WHERE institution_id = :inst_id
                  AND status = 'PUBLISHED'
                  AND (
                    (registration_deadline IS NOT NULL AND registration_deadline < :now)
                    OR (registration_deadline IS NULL AND application_deadline < :now)
                  )
                """
            ),
            {"inst_id": institution_id, "now": now},
        )

        # 2. Transition any drives with rounds to IN_PROGRESS if currently PUBLISHED or REGISTRATION_CLOSED
        await self.db.execute(
            text(
                """
                UPDATE placement_drives
                SET status = 'IN_PROGRESS'
                WHERE institution_id = :inst_id
                  AND status IN ('PUBLISHED', 'REGISTRATION_CLOSED')
                  AND id IN (SELECT DISTINCT drive_id FROM recruitment_rounds)
                """
            ),
            {"inst_id": institution_id},
        )
        await self.db.commit()

        query = (
            select(PlacementDrive)
            .options(
                selectinload(PlacementDrive.company),
                selectinload(PlacementDrive.job_positions),
                selectinload(PlacementDrive.documents),
                selectinload(PlacementDrive.eligible_batches).selectinload(DriveEligibleBatch.batch),
                selectinload(PlacementDrive.recruiters).selectinload(DriveRecruiter.recruiter),
            )
            .where(PlacementDrive.institution_id == institution_id)
        )

        if student_view:
            # Students never see DRAFT drives
            query = query.where(
                PlacementDrive.status.in_(["PUBLISHED", "REGISTRATION_CLOSED", "IN_PROGRESS", "COMPLETED"])
            )
        elif status_filter:
            query = query.where(PlacementDrive.status == status_filter)

        if company_id:
            query = query.where(PlacementDrive.company_id == company_id)

        if batch_id:
            query = query.join(PlacementDrive.eligible_batches).where(DriveEligibleBatch.batch_id == batch_id)

        query = query.order_by(PlacementDrive.application_deadline.asc())
        res = await self.db.execute(query)
        return list(res.scalars().all())