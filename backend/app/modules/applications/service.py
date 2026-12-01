from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
)
from app.core.permissions import UserRole
from app.modules.applications.models import Application, ApplicationStageHistory
from app.modules.applications.schemas import (
    ApplicationResponse,
    ApplicationStageHistoryResponse,
    ApplicationStageTransitionRequest,
    ApplicationSubmitRequest,
    ApplicationWithdrawRequest,
    BulkStageTransitionRequest,
    CandidatePipelineItem,
    DrivePipelineResponse,
    RoleRegistrationBreakdown,
)
from app.modules.auth.models import User
from app.modules.companies.models import CandidateDataAccessLog
from app.modules.drives.models import DriveEligibleBatch, DriveRecruiter, JobPosition, PlacementDrive
from app.modules.eligibility.service import EligibilityService
from app.modules.offers.models import Offer
from app.modules.policies.models import StudentPlacementStatus
from app.modules.policies.service import PolicyService
from app.modules.students.models import StudentDocument, StudentProfile


class ApplicationService:
    @staticmethod
    def _application_eager_options():
        return [
            selectinload(Application.drive).selectinload(PlacementDrive.company),
            selectinload(Application.drive).selectinload(PlacementDrive.job_positions),
            selectinload(Application.student).selectinload(StudentProfile.user),
            selectinload(Application.student).selectinload(StudentProfile.department),
            selectinload(Application.student).selectinload(StudentProfile.academic_record),
            selectinload(Application.job_position),
            selectinload(Application.resume),
            selectinload(Application.stage_history).selectinload(ApplicationStageHistory.changed_by),
        ]

    @classmethod
    def format_application_response(cls, app: Application) -> ApplicationResponse:
        drive = app.drive
        student = app.student
        history_items = [
            ApplicationStageHistoryResponse(
                id=h.id,
                application_id=h.application_id,
                from_stage=h.from_stage,
                to_stage=h.to_stage,
                changed_by_user_id=h.changed_by_user_id,
                changed_by_name=h.changed_by.full_name if h.changed_by else None,
                notes=h.notes,
                created_at=h.created_at,
            )
            for h in sorted(app.stage_history, key=lambda x: x.created_at, reverse=True)
        ]
        ctc = float(drive.job_positions[0].total_ctc) if drive.job_positions else 0.0
        cgpa = float(student.academic_record.current_cgpa) if student.academic_record else 0.0

        return ApplicationResponse(
            id=app.id,
            drive_id=app.drive_id,
            drive_title=drive.title,
            company_name=drive.company.legal_name if drive.company else "Unknown Company",
            student_id=app.student_id,
            student_name=student.user.full_name if student.user else "Unknown Student",
            student_roll_number=student.roll_number,
            student_department=student.department.name if student.department else "",
            student_cgpa=cgpa,
            job_position_id=app.job_position_id,
            job_position_title=app.job_position.role_title if ("job_position" in app.__dict__ and app.job_position) else None,
            resume_document_id=app.resume_document_id,
            resume_title=app.resume.title if app.resume else "Resume Document",
            status=app.status,
            applied_at=app.applied_at,
            details_acknowledged_at=app.details_acknowledged_at,
            bond_acknowledged_at=app.bond_acknowledged_at,
            source=app.source or "MANUAL",
            withdrawn_at=app.withdrawn_at,
            withdrawal_reason=app.withdrawal_reason,
            total_ctc=ctc,
            stage_history=history_items,
        )

    @classmethod
    async def submit_application(
        cls,
        db: AsyncSession,
        student_user_id: int,
        institution_id: int,
        payload: ApplicationSubmitRequest,
    ) -> ApplicationResponse:
        # 1. Resolve student profile
        stud_stmt = (
            select(StudentProfile)
            .where(
                StudentProfile.user_id == student_user_id,
                StudentProfile.institution_id == institution_id,
            )
            .options(
                selectinload(StudentProfile.academic_record),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
            )
        )
        res_stud = await db.execute(stud_stmt)
        student = res_stud.scalars().first()
        if not student:
            user_res = await db.execute(select(User).where(User.id == student_user_id))
            user = user_res.scalars().first()
            if user and (user.role == "STUDENT" or user.role == UserRole.STUDENT):
                from app.modules.students.service import StudentService
                student = await StudentService.auto_provision_student_profile(db, user, institution_id)

        if not student:
            raise NotFoundException("Student profile not found for this institution")

        # 2. Fetch drive details
        drive_stmt = (
            select(PlacementDrive)
            .where(
                PlacementDrive.id == payload.drive_id,
                PlacementDrive.institution_id == institution_id,
            )
            .options(
                selectinload(PlacementDrive.company),
                selectinload(PlacementDrive.job_positions),
                selectinload(PlacementDrive.eligible_batches),
            )
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found")

        # Invariant checks
        if drive.status != "PUBLISHED":
            raise BadRequestException(f"Applications are not accepted for drives in '{drive.status}' status")

        now = datetime.now(timezone.utc)
        deadline = drive.application_deadline
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        if deadline < now:
            raise BadRequestException("Application deadline for this drive has expired")

        # Mandatory marksheet verification gate (v4 requirement)
        is_verified = (
            student.verification_status == "VERIFIED"
            or student.is_verified
        )
        if not is_verified:
            raise ForbiddenException(
                "Your academic profile and 10th, 12th, and College marksheets must be verified and approved by the TPO or Student Coordinator before you can apply to any drive.",
                code="STUDENT_NOT_VERIFIED",
            )

        # 3. Check batch eligibility if batches are configured
        if drive.eligible_batches:
            allowed_batch_ids = {b.batch_id for b in drive.eligible_batches}
            if student.batch_id not in allowed_batch_ids:
                raise ForbiddenException("Your academic batch is not eligible for this placement drive")

        # 4. Check Company Eligibility (Phase 7 Engine)
        elig_svc = EligibilityService(db)
        elig_res = await elig_svc.evaluate_student(payload.drive_id, student.id, institution_id)
        if not elig_res.is_eligible:
            reasons = "; ".join(elig_res.failing_reasons)
            raise ForbiddenException(f"Candidate does not meet drive eligibility criteria: {reasons}")

        # 5. Check Institutional Placement Policy (Phase 8 Engine)
        policy_res = await PolicyService.check_policy_compliance(db, student.id, payload.drive_id, institution_id)
        if not policy_res.is_policy_compliant:
            reasons = "; ".join(policy_res.failing_reasons)
            raise ForbiddenException(f"Application restricted by institutional placement policy: {reasons}")

        # 6. Resolve Resume Document
        resume_doc = None
        if payload.resume_document_id:
            doc_stmt = select(StudentDocument).where(
                StudentDocument.id == payload.resume_document_id,
                StudentDocument.student_id == student.id,
            )
            res_doc = await db.execute(doc_stmt)
            resume_doc = res_doc.scalars().first()
            if not resume_doc:
                raise BadRequestException("Selected resume document was not found or does not belong to you")
        else:
            # Pick default resume or most recent
            doc_stmt = (
                select(StudentDocument)
                .where(StudentDocument.student_id == student.id, StudentDocument.document_type == "RESUME")
                .order_by(StudentDocument.is_default_resume.desc(), StudentDocument.created_at.desc())
            )
            res_doc = await db.execute(doc_stmt)
            resume_doc = res_doc.scalars().first()
            if not resume_doc:
                raise BadRequestException("You must upload a PDF resume before applying to this placement drive.")

        # Check bond acknowledgement if drive has bond
        if drive.bond_required and not payload.bond_acknowledged:
            raise BadRequestException("You must review and acknowledge the bond terms for this drive before applying")

        details_ack = now if payload.details_acknowledged else None
        bond_ack = now if (drive.bond_required and payload.bond_acknowledged) else None

        # 7. Check for existing application (Handle duplicate / re-application)
        existing_stmt = select(Application).where(
            Application.drive_id == payload.drive_id,
            Application.student_id == student.id,
        )
        res_existing = await db.execute(existing_stmt)
        existing_app = res_existing.scalars().first()

        status_record = await PolicyService.get_or_create_student_status(db, student.id, institution_id)

        if existing_app:
            if existing_app.status == "WITHDRAWN":
                # Re-activate application
                existing_app.status = "APPLIED"
                existing_app.job_position_id = payload.job_position_id
                existing_app.resume_document_id = resume_doc.id
                existing_app.applied_at = now
                existing_app.details_acknowledged_at = details_ack
                existing_app.bond_acknowledged_at = bond_ack
                existing_app.withdrawn_at = None
                existing_app.withdrawal_reason = None
                app = existing_app
            else:
                raise ConflictException("You have already submitted an active application for this placement drive")
        else:
            app = Application(
                drive_id=payload.drive_id,
                student_id=student.id,
                job_position_id=payload.job_position_id,
                resume_document_id=resume_doc.id,
                status="APPLIED",
                applied_at=now,
                details_acknowledged_at=details_ack,
                bond_acknowledged_at=bond_ack,
                source="MANUAL",
            )
            db.add(app)
            try:
                await db.flush()
            except IntegrityError:
                await db.rollback()
                raise ConflictException("You have already submitted an application for this placement drive")

        # Increment active application count
        status_record.active_applications_count += 1

        # Record stage history
        history = ApplicationStageHistory(
            application_id=app.id,
            from_stage=None,
            to_stage="APPLIED",
            changed_by_user_id=student_user_id,
            notes="Initial candidate application submission",
        )
        db.add(history)
        await db.commit()

        # Re-fetch with eager options
        return await cls.get_application_by_id(db, app.id)

    @classmethod
    async def get_application_by_id(cls, db: AsyncSession, application_id: int) -> ApplicationResponse:
        stmt = (
            select(Application)
            .where(Application.id == application_id)
            .options(*cls._application_eager_options())
        )
        res = await db.execute(stmt)
        app = res.scalars().first()
        if not app:
            raise NotFoundException("Application not found")
        return cls.format_application_response(app)

    @classmethod
    async def withdraw_application(
        cls,
        db: AsyncSession,
        student_user_id: int,
        application_id: int,
        payload: ApplicationWithdrawRequest,
    ) -> ApplicationResponse:
        stmt = (
            select(Application)
            .where(Application.id == application_id)
            .options(
                selectinload(Application.drive),
                selectinload(Application.student),
            )
        )
        res = await db.execute(stmt)
        app = res.scalars().first()
        if not app:
            raise NotFoundException("Application not found")

        if app.student.user_id != student_user_id:
            raise ForbiddenException("You cannot withdraw an application that does not belong to you")

        if app.status == "WITHDRAWN":
            raise BadRequestException("This application is already withdrawn")

        # Invariant: can only withdraw while drive is in PUBLISHED state and before deadline
        now = datetime.now(timezone.utc)
        deadline = app.drive.withdrawal_deadline or app.drive.application_deadline
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)

        if app.drive.status != "PUBLISHED" or deadline < now:
            raise BadRequestException("Applications cannot be withdrawn once the withdrawal deadline has passed")

        if app.status in ["SELECTED", "OFFER_ISSUED", "OFFER_ACCEPTED", "OFFER_DECLINED"]:
            raise BadRequestException("Cannot withdraw after candidate selection or offer issuance. Please contact TPO.")

        old_stage = app.status
        app.status = "WITHDRAWN"
        app.withdrawn_at = now
        app.withdrawal_reason = payload.reason

        # Decrement active application count
        status_stmt = select(StudentPlacementStatus).where(
            StudentPlacementStatus.student_id == app.student_id
        )
        res_st = await db.execute(status_stmt)
        status_rec = res_st.scalars().first()
        if status_rec and status_rec.active_applications_count > 0:
            status_rec.active_applications_count -= 1

        history = ApplicationStageHistory(
            application_id=app.id,
            from_stage=old_stage,
            to_stage="WITHDRAWN",
            changed_by_user_id=student_user_id,
            source="MANUAL",
            notes=f"Candidate withdrawal: {payload.reason}",
        )
        db.add(history)
        await db.commit()

        return await cls.get_application_by_id(db, app.id)

    @classmethod
    async def switch_application_resume(
        cls,
        db: AsyncSession,
        student_user_id: int,
        application_id: int,
        new_resume_document_id: int,
    ) -> ApplicationResponse:
        stmt = (
            select(Application)
            .where(Application.id == application_id)
            .options(
                selectinload(Application.drive),
                selectinload(Application.student),
                selectinload(Application.resume),
            )
        )
        res = await db.execute(stmt)
        app = res.scalars().first()
        if not app:
            raise NotFoundException("Application not found")

        if app.student.user_id != student_user_id:
            raise ForbiddenException("You cannot modify an application that does not belong to you")

        if app.status == "WITHDRAWN":
            raise BadRequestException("Cannot change resume for a withdrawn application")

        now = datetime.now(timezone.utc)
        deadline = app.drive.application_deadline
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)

        if app.drive.status != "PUBLISHED" or deadline < now:
            raise BadRequestException("Resumes are locked because the registration deadline has closed")

        # Verify document belongs to student
        doc_stmt = select(StudentDocument).where(
            StudentDocument.id == new_resume_document_id,
            StudentDocument.student_id == app.student_id,
        )
        res_doc = await db.execute(doc_stmt)
        new_doc = res_doc.scalars().first()
        if not new_doc:
            raise BadRequestException("Selected resume document was not found or does not belong to you")

        old_doc_title = app.resume.title if app.resume else f"Document #{app.resume_document_id}"
        app.resume_document_id = new_doc.id

        history = ApplicationStageHistory(
            application_id=app.id,
            from_stage=app.status,
            to_stage=app.status,
            changed_by_user_id=student_user_id,
            source="MANUAL",
            notes=f"Candidate switched resume from '{old_doc_title}' to '{new_doc.title}'",
        )
        db.add(history)
        await db.commit()

        return await cls.get_application_by_id(db, app.id)

    @classmethod
    async def transition_stage(
        cls,
        db: AsyncSession,
        user: User,
        application_id: int,
        institution_id: int,
        payload: ApplicationStageTransitionRequest,
    ) -> ApplicationResponse:
        stmt = (
            select(Application)
            .where(Application.id == application_id)
            .options(
                selectinload(Application.drive),
                selectinload(Application.student),
            )
        )
        res = await db.execute(stmt)
        app = res.scalars().first()
        if not app:
            raise NotFoundException("Application not found")

        if app.drive.institution_id != institution_id:
            raise ForbiddenException("Application belongs to a different institution")

        # Recruiter Scoping Check
        if user.role == UserRole.RECRUITER:
            rec_stmt = select(DriveRecruiter).where(
                DriveRecruiter.drive_id == app.drive_id,
                DriveRecruiter.recruiter_user_id == user.id,
            )
            res_rec = await db.execute(rec_stmt)
            if not res_rec.scalars().first():
                raise ForbiddenException("You are not an authorized recruiter for this placement drive")

        old_stage = app.status
        app.status = payload.to_stage

        # If terminal rejection or decline, decrement active application count
        if payload.to_stage in ["REJECTED", "OFFER_DECLINED"]:
            st_stmt = select(StudentPlacementStatus).where(StudentPlacementStatus.student_id == app.student_id)
            res_st = await db.execute(st_stmt)
            status_rec = res_st.scalars().first()
            if status_rec and status_rec.active_applications_count > 0:
                status_rec.active_applications_count -= 1

        history = ApplicationStageHistory(
            application_id=app.id,
            from_stage=old_stage,
            to_stage=payload.to_stage,
            changed_by_user_id=user.id,
            notes=payload.notes or f"Stage transition to {payload.to_stage}",
        )
        db.add(history)
        await db.commit()

        return await cls.get_application_by_id(db, app.id)

    @classmethod
    async def bulk_transition_stages(
        cls,
        db: AsyncSession,
        user: User,
        drive_id: int,
        institution_id: int,
        payload: BulkStageTransitionRequest,
    ) -> int:
        drive_stmt = select(PlacementDrive).where(
            PlacementDrive.id == drive_id,
            PlacementDrive.institution_id == institution_id,
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found")

        if user.role == UserRole.RECRUITER:
            rec_stmt = select(DriveRecruiter).where(
                DriveRecruiter.drive_id == drive_id,
                DriveRecruiter.recruiter_user_id == user.id,
            )
            res_rec = await db.execute(rec_stmt)
            if not res_rec.scalars().first():
                raise ForbiddenException("You are not an authorized recruiter for this placement drive")

        stmt = select(Application).where(
            Application.drive_id == drive_id,
            Application.id.in_(payload.application_ids),
        )
        res_apps = await db.execute(stmt)
        apps = res_apps.scalars().all()

        updated_count = 0
        for app in apps:
            old_stage = app.status
            app.status = payload.to_stage
            history = ApplicationStageHistory(
                application_id=app.id,
                from_stage=old_stage,
                to_stage=payload.to_stage,
                changed_by_user_id=user.id,
                notes=payload.notes or f"Bulk transition to {payload.to_stage}",
            )
            db.add(history)
            updated_count += 1

        await db.commit()
        return updated_count

    @classmethod
    async def get_drive_pipeline(
        cls,
        db: AsyncSession,
        user: User,
        drive_id: int,
        institution_id: int,
        stage_filter: Optional[str] = None,
        position_id: Optional[int] = None,
        ip_address: Optional[str] = None,
    ) -> DrivePipelineResponse:
        drive_stmt = (
            select(PlacementDrive)
            .where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
            .options(
                selectinload(PlacementDrive.company),
                selectinload(PlacementDrive.job_positions),
            )
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found")

        # Recruiter Scoping Check
        if user.role == UserRole.RECRUITER:
            rec_stmt = select(DriveRecruiter).where(
                DriveRecruiter.drive_id == drive_id,
                DriveRecruiter.recruiter_user_id == user.id,
            )
            res_rec = await db.execute(rec_stmt)
            if not res_rec.scalars().first():
                raise ForbiddenException("You are not an assigned recruiter for this placement drive")

        # Fetch all applications for aggregate counts and role breakdown
        all_apps_query = select(Application).where(Application.drive_id == drive_id)
        res_all_apps = await db.execute(all_apps_query)
        all_drive_apps = res_all_apps.scalars().all()
        total_registered = len(all_drive_apps)

        # Build role registration breakdown
        roles_breakdown: List[RoleRegistrationBreakdown] = []
        for pos in (drive.job_positions or []):
            pos_apps = sum(1 for a in all_drive_apps if a.job_position_id == pos.id)
            pct = (pos_apps / total_registered * 100.0) if total_registered > 0 else 0.0
            roles_breakdown.append(
                RoleRegistrationBreakdown(
                    position_id=pos.id,
                    role_title=pos.role_title,
                    employment_type=getattr(pos, "job_type", "FULL_TIME"),
                    openings=pos.openings,
                    registered_count=pos_apps,
                    percentage_of_total=round(pct, 1),
                )
            )

        # Stage counts
        stages_count: Dict[str, int] = {}
        for a in all_drive_apps:
            stages_count[a.status] = stages_count.get(a.status, 0) + 1

        # Fetch applications for the candidate cards (with position_id and stage_filter)
        stmt = (
            select(Application)
            .where(Application.drive_id == drive_id)
            .options(
                selectinload(Application.student).selectinload(StudentProfile.user),
                selectinload(Application.student).selectinload(StudentProfile.department),
                selectinload(Application.student).selectinload(StudentProfile.academic_record),
                selectinload(Application.job_position),
                selectinload(Application.resume),
            )
            .order_by(Application.applied_at.desc())
        )
        if stage_filter:
            stmt = stmt.where(Application.status == stage_filter.upper())
        if position_id:
            stmt = stmt.where(Application.job_position_id == position_id)

        res_apps = await db.execute(stmt)
        applications = res_apps.scalars().all()

        # Recruiter candidate access logging
        if user.role == UserRole.RECRUITER and applications:
            for app in applications[:10]:  # Log access for first page/sample
                log_entry = CandidateDataAccessLog(
                    recruiter_user_id=user.id,
                    student_profile_id=app.student_id,
                    drive_id=drive_id,
                    access_type="VIEW_PIPELINE",
                    ip_address=ip_address,
                )
                db.add(log_entry)
            await db.commit()

        # Gather cross-company availability info for candidates
        student_ids = list({app.student_id for app in applications})
        student_offers_map: Dict[int, str] = {}
        student_interviewing_set = set()

        if student_ids:
            # 1. Offers held by students
            offers_stmt = (
                select(Offer)
                .where(
                    Offer.student_id.in_(student_ids),
                    Offer.offer_status.in_(["ISSUED", "ACCEPTED"]),
                )
                .options(selectinload(Offer.drive).selectinload(PlacementDrive.company))
            )
            res_offers = await db.execute(offers_stmt)
            for offer in res_offers.scalars().all():
                comp_name = offer.drive.company.legal_name if (offer.drive and offer.drive.company) else "Company"
                student_offers_map[offer.student_id] = f"{comp_name} (₹{float(offer.total_ctc):,.1f} LPA)"

            # 2. In interview/assessment for other drives
            other_apps_stmt = select(Application.student_id).where(
                Application.student_id.in_(student_ids),
                Application.drive_id != drive_id,
                Application.status.in_(["IN_ASSESSMENT", "IN_INTERVIEW"]),
            )
            res_other = await db.execute(other_apps_stmt)
            student_interviewing_set = set(res_other.scalars().all())

        candidates = []
        for app in applications:
            avail = "AVAILABLE"
            held_summary = None
            if app.student_id in student_offers_map:
                avail = "OFFER_HELD"
                held_summary = student_offers_map[app.student_id]
            elif app.student_id in student_interviewing_set:
                avail = "INTERVIEWING_ELSEWHERE"

            candidates.append(
                CandidatePipelineItem(
                    application_id=app.id,
                    student_id=app.student_id,
                    student_name=app.student.user.full_name if (app.student and app.student.user) else "Candidate",
                    roll_number=app.student.roll_number if app.student else "",
                    department_code=app.student.department.code if (app.student and app.student.department) else "GEN",
                    current_cgpa=float(app.student.cgpa) if (app.student and app.student.cgpa is not None) else (float(app.student.academic_record.current_cgpa) if (app.student and app.student.academic_record and app.student.academic_record.current_cgpa is not None) else 0.0),
                    active_backlogs=app.student.active_backlogs if (app.student and app.student.active_backlogs is not None) else (app.student.academic_record.active_backlogs if (app.student and app.student.academic_record) else 0),
                    job_position_id=app.job_position_id,
                    job_position_title=app.job_position.role_title if app.job_position else None,
                    resume_document_id=app.resume_document_id,
                    resume_title=app.resume.title if app.resume else None,
                    resume_url=f"/api/v1/students/documents/{app.resume_document_id}/download" if app.resume_document_id else None,
                    status=app.status,
                    availability_status=avail,
                    held_offer_summary=held_summary,
                    applied_at=app.applied_at,
                    stage_updated_at=app.updated_at,
                )
            )

        company_logo = drive.company.logo_url if drive.company else None
        company_name = drive.company.legal_name if drive.company else "Company"

        return DrivePipelineResponse(
            drive_id=drive.id,
            drive_title=drive.title,
            company_id=drive.company_id,
            company_name=company_name,
            company_logo_url=company_logo,
            drive_code=drive.drive_code,
            status=drive.status,
            total_registered=total_registered,
            total_applicants=total_registered,
            roles_breakdown=roles_breakdown,
            stages_count=stages_count,
            candidates=candidates,
        )

    @classmethod
    async def get_my_applications(
        cls,
        db: AsyncSession,
        student_user_id: int,
    ) -> List[ApplicationResponse]:
        stud_stmt = select(StudentProfile).where(StudentProfile.user_id == student_user_id)
        res_stud = await db.execute(stud_stmt)
        student = res_stud.scalars().first()
        if not student:
            return []

        stmt = (
            select(Application)
            .where(Application.student_id == student.id)
            .options(*cls._application_eager_options())
            .order_by(Application.applied_at.desc())
        )
        res = await db.execute(stmt)
        apps = res.scalars().all()
        return [cls.format_application_response(a) for a in apps]