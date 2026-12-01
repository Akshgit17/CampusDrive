import csv
from datetime import date, datetime, timezone
import io
from typing import Any, Dict, List, Optional
from sqlalchemy import delete, func, select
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
from app.modules.auth.models import User
from app.modules.drives.models import DriveRecruiter, PlacementDrive
from app.modules.rounds.models import CandidateRoundResult, RecruitmentRound
from app.modules.rounds.schemas import (
    BulkAttendanceUpdateRequest,
    BulkScoreImportResult,
    CandidateAttendanceItem,
    CandidateAttendanceUpdateRequest,
    CandidateRoundResultCreate,
    CandidateRoundResultResponse,
    CandidateRoundResultUpdate,
    RecruitmentRoundCreate,
    RecruitmentRoundResponse,
    RecruitmentRoundUpdate,
    RoundAttendanceRosterResponse,
    StudentDriveTimelineResponse,
    StudentRoundTimelineItem,
)
from app.modules.students.models import StudentProfile


class RoundService:
    @staticmethod
    def _format_round_response(
        round_obj: RecruitmentRound,
        counts: Optional[Dict[str, int]] = None,
    ) -> RecruitmentRoundResponse:
        c = counts or {}
        passed = c.get("PASSED", 0)
        failed = c.get("FAILED", 0)
        absent = c.get("ABSENT", 0)
        pending = c.get("_computed_pending", c.get("PENDING", 0))
        total = c.get("_computed_total", passed + failed + pending + absent)

        return RecruitmentRoundResponse(
            id=round_obj.id,
            drive_id=round_obj.drive_id,
            round_number=round_obj.round_number,
            name=round_obj.name,
            round_type=round_obj.round_type,
            description=round_obj.description,
            cutoff_score=float(round_obj.cutoff_score) if round_obj.cutoff_score is not None else None,
            is_completed=round_obj.is_completed,
            scheduled_date=round_obj.scheduled_date,
            start_time=round_obj.start_time,
            end_time=round_obj.end_time,
            venue_mode=round_obj.venue_mode or "OFFLINE",
            venue_location=round_obj.venue_location,
            meeting_link=round_obj.meeting_link,
            instructions=round_obj.instructions,
            status=round_obj.status or "SCHEDULED",
            total_candidates=total,
            passed_count=passed,
            failed_count=failed,
            pending_count=pending,
            absent_count=absent,
            created_at=round_obj.created_at,
        )

    @classmethod
    def _format_result_response(cls, res: CandidateRoundResult) -> CandidateRoundResultResponse:
        app = res.application
        student = app.student if app else None
        return CandidateRoundResultResponse(
            id=res.id,
            round_id=res.round_id,
            application_id=res.application_id,
            student_id=student.id if student else 0,
            student_name=student.user.full_name if (student and student.user) else "Candidate",
            roll_number=student.roll_number if student else "",
            score=float(res.score) if res.score is not None else None,
            result_status=res.result_status,
            evaluator_feedback=res.evaluator_feedback,
            reviewed_by_user_id=res.reviewed_by_user_id,
            reviewed_by_name=res.reviewed_by.full_name if res.reviewed_by else None,
            attendance_status=res.attendance_status or "UNMARKED",
            checked_in_at=res.checked_in_at,
            attendance_notes=res.attendance_notes,
            created_at=res.created_at,
            updated_at=res.updated_at,
        )

    @classmethod
    async def _check_recruiter_access(
        cls,
        db: AsyncSession,
        user: User,
        drive_id: int,
    ) -> None:
        if user.role == UserRole.RECRUITER:
            stmt = select(DriveRecruiter).where(
                DriveRecruiter.drive_id == drive_id,
                DriveRecruiter.recruiter_user_id == user.id,
            )
            res = await db.execute(stmt)
            if not res.scalars().first():
                raise ForbiddenException("You are not an assigned recruiter for this placement drive")

    @classmethod
    async def create_round(
        cls,
        db: AsyncSession,
        drive_id: int,
        institution_id: int,
        user: User,
        payload: RecruitmentRoundCreate,
    ) -> RecruitmentRoundResponse:
        # Validate drive
        drive_stmt = select(PlacementDrive).where(
            PlacementDrive.id == drive_id,
            PlacementDrive.institution_id == institution_id,
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found")

        await cls._check_recruiter_access(db, user, drive_id)

        # Check unique round number
        exist_stmt = select(RecruitmentRound).where(
            RecruitmentRound.drive_id == drive_id,
            RecruitmentRound.round_number == payload.round_number,
        )
        res_exist = await db.execute(exist_stmt)
        if res_exist.scalars().first():
            raise ConflictException(f"Round number {payload.round_number} already exists for this drive")

        round_obj = RecruitmentRound(
            drive_id=drive_id,
            round_number=payload.round_number,
            name=payload.name,
            round_type=payload.round_type,
            description=payload.description,
            cutoff_score=payload.cutoff_score,
            is_completed=False,
            scheduled_date=payload.scheduled_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            venue_mode=payload.venue_mode or "OFFLINE",
            venue_location=payload.venue_location,
            meeting_link=payload.meeting_link,
            instructions=payload.instructions,
            status=payload.status or "SCHEDULED",
        )
        db.add(round_obj)
        await db.flush()

        # If Round 1, automatically seed all active applicants of the drive
        if payload.round_number == 1:
            apps_stmt = select(Application).where(
                Application.drive_id == drive_id,
                Application.status.in_(["APPLIED", "SHORTLISTED", "IN_ASSESSMENT"]),
            )
            res_apps = await db.execute(apps_stmt)
            active_apps = res_apps.scalars().all()
            for app in active_apps:
                res_entry = CandidateRoundResult(
                    round_id=round_obj.id,
                    application_id=app.id,
                    result_status="PENDING",
                )
                db.add(res_entry)

        # Automatically transition drive to IN_PROGRESS when rounds are scheduled/created
        drive_target = getattr(round_obj, "drive", None)
        if drive_target and drive_target.status in ["PUBLISHED", "REGISTRATION_CLOSED"]:
            drive_target.status = "IN_PROGRESS"

        await db.commit()
        await db.refresh(round_obj)

        counts = {"PENDING": len(active_apps)} if payload.round_number == 1 else {}
        return cls._format_round_response(round_obj, counts)

    @classmethod
    async def get_rounds_for_drive(
        cls,
        db: AsyncSession,
        drive_id: int,
        institution_id: int,
        user: User,
    ) -> List[RecruitmentRoundResponse]:
        drive_stmt = select(PlacementDrive).where(
            PlacementDrive.id == drive_id,
            PlacementDrive.institution_id == institution_id,
        )
        res_drive = await db.execute(drive_stmt)
        if not res_drive.scalars().first():
            raise NotFoundException("Placement drive not found")

        await cls._check_recruiter_access(db, user, drive_id)

        stmt = (
            select(RecruitmentRound)
            .where(RecruitmentRound.drive_id == drive_id)
            .order_by(RecruitmentRound.round_number)
        )
        res = await db.execute(stmt)
        rounds = res.scalars().all()

        # Query total active candidates for the drive
        drive_apps_stmt = select(func.count(Application.id)).where(
            Application.drive_id == drive_id,
            Application.status.notin_(["WITHDRAWN"]),
        )
        total_drive_apps = (await db.execute(drive_apps_stmt)).scalar() or 0

        responses = []
        for r in rounds:
            # Query counts
            count_stmt = (
                select(CandidateRoundResult.result_status, func.count(CandidateRoundResult.id))
                .where(CandidateRoundResult.round_id == r.id)
                .group_by(CandidateRoundResult.result_status)
            )
            res_counts = await db.execute(count_stmt)
            counts = {row[0]: row[1] for row in res_counts.all()}

            passed = counts.get("PASSED", 0)
            failed = counts.get("FAILED", 0)
            absent = counts.get("ABSENT", 0)
            recorded_pending = counts.get("PENDING", 0)
            recorded_total = passed + failed + recorded_pending + absent

            if r.round_number == 1 and total_drive_apps > recorded_total:
                counts["_computed_total"] = total_drive_apps
                counts["_computed_pending"] = max(0, total_drive_apps - passed - failed - absent)
            elif recorded_total > 0:
                counts["_computed_total"] = recorded_total
                counts["_computed_pending"] = recorded_pending
            else:
                counts["_computed_total"] = total_drive_apps if r.round_number == 1 else 0
                counts["_computed_pending"] = total_drive_apps if r.round_number == 1 else 0

            responses.append(cls._format_round_response(r, counts))

        return responses

    @classmethod
    async def get_round_results(
        cls,
        db: AsyncSession,
        round_id: int,
        institution_id: int,
        user: User,
        status_filter: Optional[str] = None,
    ) -> List[CandidateRoundResultResponse]:
        r_stmt = (
            select(RecruitmentRound)
            .where(RecruitmentRound.id == round_id)
            .options(selectinload(RecruitmentRound.drive))
        )
        res_r = await db.execute(r_stmt)
        round_obj = res_r.scalars().first()
        if not round_obj or round_obj.drive.institution_id != institution_id:
            raise NotFoundException("Recruitment round not found")

        await cls._check_recruiter_access(db, user, round_obj.drive_id)

        stmt = (
            select(CandidateRoundResult)
            .where(CandidateRoundResult.round_id == round_id)
            .options(
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.user),
                selectinload(CandidateRoundResult.reviewed_by),
            )
        )
        if status_filter:
            stmt = stmt.where(CandidateRoundResult.result_status == status_filter.upper())

        res_results = await db.execute(stmt)
        results = res_results.scalars().all()
        return [cls._format_result_response(r) for r in results]

    @classmethod
    async def update_candidate_result(
        cls,
        db: AsyncSession,
        result_id: int,
        institution_id: int,
        user: User,
        payload: CandidateRoundResultUpdate,
    ) -> CandidateRoundResultResponse:
        stmt = (
            select(CandidateRoundResult)
            .where(CandidateRoundResult.id == result_id)
            .options(
                selectinload(CandidateRoundResult.round).selectinload(RecruitmentRound.drive),
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.user),
                selectinload(CandidateRoundResult.reviewed_by),
            )
        )
        res = await db.execute(stmt)
        result = res.scalars().first()
        if not result:
            raise NotFoundException("Candidate round result not found")

        drive = result.round.drive
        if drive.institution_id != institution_id:
            raise ForbiddenException("Access forbidden")

        await cls._check_recruiter_access(db, user, drive.id)

        # Enforce sequential invariant for Round N > 1
        if result.round.round_number > 1 and payload.result_status == "PASSED":
            prev_round_stmt = select(RecruitmentRound).where(
                RecruitmentRound.drive_id == drive.id,
                RecruitmentRound.round_number == result.round.round_number - 1,
            )
            res_prev_r = await db.execute(prev_round_stmt)
            prev_round = res_prev_r.scalars().first()
            if prev_round:
                prev_res_stmt = select(CandidateRoundResult).where(
                    CandidateRoundResult.round_id == prev_round.id,
                    CandidateRoundResult.application_id == result.application_id,
                )
                res_prev_res = await db.execute(prev_res_stmt)
                prev_res = res_prev_res.scalars().first()
                if not prev_res or prev_res.result_status != "PASSED":
                    raise BadRequestException(f"Candidate cannot pass Round {result.round.round_number} without passing Round {prev_round.round_number}")

        if payload.score is not None:
            result.score = payload.score
        result.result_status = payload.result_status
        if payload.evaluator_feedback is not None:
            result.evaluator_feedback = payload.evaluator_feedback
        result.reviewed_by_user_id = user.id

        # If candidate failed, mark application as REJECTED
        if payload.result_status == "FAILED":
            app = result.application
            old_stage = app.status
            app.status = "REJECTED"
            history = ApplicationStageHistory(
                application_id=app.id,
                from_stage=old_stage,
                to_stage="REJECTED",
                changed_by_user_id=user.id,
                notes=f"Candidate eliminated in Round {result.round.round_number} ({result.round.name})",
            )
            db.add(history)

        # Synchronize progression with next round if candidate is both PASSED and PRESENT
        await cls._propagate_passed_and_present_candidates_to_next_round(
            db=db,
            drive_id=drive.id,
            current_round_id=result.round_id,
            application_ids=[result.application_id],
            user_id=user.id,
        )

        await db.commit()
        await db.refresh(result)
        return cls._format_result_response(result)

    @classmethod
    async def bulk_import_scores_csv(
        cls,
        db: AsyncSession,
        round_id: int,
        institution_id: int,
        user: User,
        csv_text: str,
        cutoff_score: Optional[float] = None,
    ) -> BulkScoreImportResult:
        r_stmt = (
            select(RecruitmentRound)
            .where(RecruitmentRound.id == round_id)
            .options(selectinload(RecruitmentRound.drive))
        )
        res_r = await db.execute(r_stmt)
        round_obj = res_r.scalars().first()
        if not round_obj or round_obj.drive.institution_id != institution_id:
            raise NotFoundException("Recruitment round not found")

        await cls._check_recruiter_access(db, user, round_obj.drive_id)

        # Parse CSV
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        total_rows = 0
        success_count = 0
        passed_count = 0
        failed_count = 0
        absent_count = 0
        errors: List[str] = []

        effective_cutoff = cutoff_score if cutoff_score is not None else (
            float(round_obj.cutoff_score) if round_obj.cutoff_score is not None else None
        )

        for row_idx, row in enumerate(reader, start=1):
            total_rows += 1
            roll_number = (
                row.get("roll_number")
                or row.get("Roll Number")
                or row.get("roll_no")
                or row.get("Roll No")
                or ""
            ).strip()

            if not roll_number:
                errors.append(f"Row {row_idx}: Missing roll number column")
                continue

            # Find student profile
            stud_stmt = select(StudentProfile).where(
                StudentProfile.institution_id == institution_id,
                StudentProfile.roll_number == roll_number,
            )
            res_stud = await db.execute(stud_stmt)
            student = res_stud.scalars().first()
            if not student:
                errors.append(f"Row {row_idx}: Student with roll number '{roll_number}' not found")
                continue

            # Find application for this drive
            app_stmt = select(Application).where(
                Application.drive_id == round_obj.drive_id,
                Application.student_id == student.id,
            )
            res_app = await db.execute(app_stmt)
            application = res_app.scalars().first()
            if not application:
                errors.append(f"Row {row_idx}: Student '{roll_number}' has not applied to this placement drive")
                continue

            # Sequential Round Invariant: if Round N > 1, must have passed Round N - 1
            if round_obj.round_number > 1:
                prev_round_stmt = select(RecruitmentRound).where(
                    RecruitmentRound.drive_id == round_obj.drive_id,
                    RecruitmentRound.round_number == round_obj.round_number - 1,
                )
                res_prev_r = await db.execute(prev_round_stmt)
                prev_round = res_prev_r.scalars().first()
                if prev_round:
                    prev_res_stmt = select(CandidateRoundResult).where(
                        CandidateRoundResult.round_id == prev_round.id,
                        CandidateRoundResult.application_id == application.id,
                    )
                    res_prev_res = await db.execute(prev_res_stmt)
                    prev_res = res_prev_res.scalars().first()
                    if not prev_res or prev_res.result_status != "PASSED":
                        errors.append(f"Row {row_idx}: Student '{roll_number}' did not pass prerequisite Round {prev_round.round_number}")
                        continue

            # Parse score & status
            score_val = None
            raw_score = row.get("score") or row.get("Score") or row.get("marks")
            if raw_score is not None and str(raw_score).strip():
                try:
                    score_val = float(str(raw_score).strip())
                except ValueError:
                    errors.append(f"Row {row_idx}: Invalid numeric score '{raw_score}'")
                    continue

            status_val = (row.get("status") or row.get("Status") or "").strip().upper()
            if not status_val:
                if effective_cutoff is not None and score_val is not None:
                    status_val = "PASSED" if score_val >= effective_cutoff else "FAILED"
                elif score_val is not None:
                    status_val = "PASSED"
                else:
                    status_val = "PENDING"

            feedback_val = (row.get("feedback") or row.get("Feedback") or row.get("notes") or "").strip()

            # Upsert candidate round result
            res_stmt = select(CandidateRoundResult).where(
                CandidateRoundResult.round_id == round_id,
                CandidateRoundResult.application_id == application.id,
            )
            res_exist = await db.execute(res_stmt)
            cand_res = res_exist.scalars().first()

            if not cand_res:
                cand_res = CandidateRoundResult(
                    round_id=round_id,
                    application_id=application.id,
                    score=score_val,
                    result_status=status_val,
                    evaluator_feedback=feedback_val or None,
                    reviewed_by_user_id=user.id,
                )
                db.add(cand_res)
            else:
                cand_res.score = score_val
                cand_res.result_status = status_val
                if feedback_val:
                    cand_res.evaluator_feedback = feedback_val
                cand_res.reviewed_by_user_id = user.id

            success_count += 1
            if status_val == "PASSED":
                passed_count += 1
            elif status_val == "FAILED":
                failed_count += 1
                # Mark application rejected
                if application.status != "REJECTED":
                    application.status = "REJECTED"
                    history = ApplicationStageHistory(
                        application_id=application.id,
                        from_stage=application.status,
                        to_stage="REJECTED",
                        changed_by_user_id=user.id,
                        notes=f"Eliminated via score import in Round {round_obj.round_number}",
                    )
                    db.add(history)
            elif status_val == "ABSENT":
                absent_count += 1

        # Auto-advance any candidates who are both PASSED and PRESENT
        await cls._propagate_passed_and_present_candidates_to_next_round(
            db=db,
            drive_id=round_obj.drive_id,
            current_round_id=round_id,
            user_id=user.id,
        )

        await db.commit()

        return BulkScoreImportResult(
            total_rows=total_rows,
            success_count=success_count,
            passed_count=passed_count,
            failed_count=failed_count,
            absent_count=absent_count,
            errors=errors,
        )

    @classmethod
    async def _propagate_passed_and_present_candidates_to_next_round(
        cls,
        db: AsyncSession,
        drive_id: int,
        current_round_id: int,
        application_ids: Optional[List[int]] = None,
        user_id: Optional[int] = None,
        allow_unmarked: bool = False,
    ) -> List[int]:
        """
        Ensures that candidates in current_round who are both PASSED (shortlisted)
        and marked PRESENT are enrolled in the next sequential round (round_number + 1)
        for this drive. If allow_unmarked is True, candidates who are PASSED and not ABSENT
        are also qualified (used upon official round completion).
        If a candidate is NOT qualified and was previously unmarked in next round,
        their unmarked next round entry is removed.
        """
        current_r = await db.get(RecruitmentRound, current_round_id)
        if not current_r:
            return []

        next_r_stmt = (
            select(RecruitmentRound)
            .where(
                RecruitmentRound.drive_id == drive_id,
                RecruitmentRound.round_number == current_r.round_number + 1,
            )
        )
        next_round = (await db.execute(next_r_stmt)).scalars().first()
        if not next_round:
            return []

        cand_stmt = (
            select(CandidateRoundResult)
            .where(CandidateRoundResult.round_id == current_round_id)
            .options(selectinload(CandidateRoundResult.application))
        )
        if application_ids:
            cand_stmt = cand_stmt.where(CandidateRoundResult.application_id.in_(application_ids))

        results = (await db.execute(cand_stmt)).scalars().all()

        advanced_app_ids = []
        for cr in results:
            if allow_unmarked:
                is_qualified = (cr.result_status == "PASSED" and cr.attendance_status != "ABSENT")
            else:
                is_qualified = (cr.result_status == "PASSED" and cr.attendance_status == "PRESENT")

            next_cand_stmt = select(CandidateRoundResult).where(
                CandidateRoundResult.round_id == next_round.id,
                CandidateRoundResult.application_id == cr.application_id,
            )
            next_res = (await db.execute(next_cand_stmt)).scalars().first()

            if is_qualified:
                if not next_res:
                    new_entry = CandidateRoundResult(
                        round_id=next_round.id,
                        application_id=cr.application_id,
                        result_status="PENDING",
                        attendance_status="UNMARKED",
                    )
                    db.add(new_entry)
                    advanced_app_ids.append(cr.application_id)

                    app = cr.application
                    if app and app.status not in ["REJECTED", "WITHDRAWN"]:
                        old_stage = app.status
                        new_stage = "IN_INTERVIEW" if "INTERVIEW" in next_round.round_type else "IN_ASSESSMENT"
                        app.status = new_stage
                        history = ApplicationStageHistory(
                            application_id=app.id,
                            from_stage=old_stage,
                            to_stage=new_stage,
                            changed_by_user_id=user_id,
                            notes=f"Shortlisted & Present: Advanced to Round {next_round.round_number} ({next_round.name})",
                        )
                        db.add(history)
            else:
                # If candidate is no longer qualified and has an unmarked pending entry in next round, remove it
                if next_res and next_res.attendance_status == "UNMARKED" and next_res.result_status == "PENDING":
                    await db.delete(next_res)

        return advanced_app_ids

    @classmethod
    async def complete_round_and_seed_next(
        cls,
        db: AsyncSession,
        round_id: int,
        institution_id: int,
        user: User,
    ) -> RecruitmentRoundResponse:
        r_stmt = (
            select(RecruitmentRound)
            .where(RecruitmentRound.id == round_id)
            .options(selectinload(RecruitmentRound.drive))
        )
        res_r = await db.execute(r_stmt)
        round_obj = res_r.scalars().first()
        if not round_obj or round_obj.drive.institution_id != institution_id:
            raise NotFoundException("Recruitment round not found")

        await cls._check_recruiter_access(db, user, round_obj.drive_id)

        # Mark any remaining PENDING candidates as ABSENT
        pend_stmt = select(CandidateRoundResult).where(
            CandidateRoundResult.round_id == round_id,
            CandidateRoundResult.result_status == "PENDING",
        )
        res_pend = await db.execute(pend_stmt)
        for pending_res in res_pend.scalars().all():
            pending_res.result_status = "ABSENT"
            pending_res.evaluator_feedback = "Candidate marked absent upon round closure"

        round_obj.is_completed = True

        # Check for next round
        next_round_stmt = select(RecruitmentRound).where(
            RecruitmentRound.drive_id == round_obj.drive_id,
            RecruitmentRound.round_number == round_obj.round_number + 1,
        )
        res_next_r = await db.execute(next_round_stmt)
        next_round = res_next_r.scalars().first()

        if next_round:
            # Advance all candidates who are PASSED and not ABSENT to next round
            await cls._propagate_passed_and_present_candidates_to_next_round(
                db=db,
                drive_id=round_obj.drive_id,
                current_round_id=round_id,
                user_id=user.id,
                allow_unmarked=True,
            )
        else:
            # Final round: mark passed candidates as SELECTED
            passed_stmt = select(CandidateRoundResult).where(
                CandidateRoundResult.round_id == round_id,
                CandidateRoundResult.result_status == "PASSED",
                CandidateRoundResult.attendance_status != "ABSENT",
            ).options(selectinload(CandidateRoundResult.application))
            res_passed = await db.execute(passed_stmt)
            passed_candidates = res_passed.scalars().all()
            for p in passed_candidates:
                app = p.application
                if app and app.status not in ["REJECTED", "WITHDRAWN"]:
                    old_stage = app.status
                    app.status = "SELECTED"
                    history = ApplicationStageHistory(
                        application_id=app.id,
                        from_stage=old_stage,
                        to_stage="SELECTED",
                        changed_by_user_id=user.id,
                        notes=f"Selected in Final Round {round_obj.round_number} ({round_obj.name})",
                    )
                    db.add(history)

        # Automatically transition drive to IN_PROGRESS when rounds are scheduled/created
        drive_target = getattr(round_obj, "drive", None)
        if drive_target and drive_target.status in ["PUBLISHED", "REGISTRATION_CLOSED"]:
            drive_target.status = "IN_PROGRESS"

        await db.commit()
        await db.refresh(round_obj)

        count_stmt = (
            select(CandidateRoundResult.result_status, func.count(CandidateRoundResult.id))
            .where(CandidateRoundResult.round_id == round_obj.id)
            .group_by(CandidateRoundResult.result_status)
        )
        res_counts = await db.execute(count_stmt)
        counts = {row[0]: row[1] for row in res_counts.all()}
        return cls._format_round_response(round_obj, counts)

    @classmethod
    async def update_round(
        cls,
        db: AsyncSession,
        drive_id: int,
        round_id: int,
        institution_id: int,
        user: User,
        payload: RecruitmentRoundUpdate,
    ) -> RecruitmentRoundResponse:
        drive_stmt = select(PlacementDrive).where(
            PlacementDrive.id == drive_id,
            PlacementDrive.institution_id == institution_id,
        )
        res_drive = await db.execute(drive_stmt)
        if not res_drive.scalars().first():
            raise NotFoundException("Placement drive not found")

        await cls._check_recruiter_access(db, user, drive_id)

        stmt = select(RecruitmentRound).where(
            RecruitmentRound.id == round_id,
            RecruitmentRound.drive_id == drive_id,
        )
        res = await db.execute(stmt)
        round_obj = res.scalars().first()
        if not round_obj:
            raise NotFoundException("Recruitment round not found")

        if payload.name is not None:
            round_obj.name = payload.name
        if payload.description is not None:
            round_obj.description = payload.description
        if payload.cutoff_score is not None:
            round_obj.cutoff_score = payload.cutoff_score
        if payload.is_completed is not None:
            round_obj.is_completed = payload.is_completed
        if payload.scheduled_date is not None:
            round_obj.scheduled_date = payload.scheduled_date
        if payload.start_time is not None:
            round_obj.start_time = payload.start_time
        if payload.end_time is not None:
            round_obj.end_time = payload.end_time
        if payload.venue_mode is not None:
            round_obj.venue_mode = payload.venue_mode
        if payload.venue_location is not None:
            round_obj.venue_location = payload.venue_location
        if payload.meeting_link is not None:
            round_obj.meeting_link = payload.meeting_link
        if payload.instructions is not None:
            round_obj.instructions = payload.instructions
        if payload.status is not None:
            round_obj.status = payload.status

        # Automatically transition drive to IN_PROGRESS when rounds are scheduled/created
        drive_target = getattr(round_obj, "drive", None)
        if drive_target and drive_target.status in ["PUBLISHED", "REGISTRATION_CLOSED"]:
            drive_target.status = "IN_PROGRESS"

        await db.commit()
        await db.refresh(round_obj)

        count_stmt = (
            select(CandidateRoundResult.result_status, func.count(CandidateRoundResult.id))
            .where(CandidateRoundResult.round_id == round_obj.id)
            .group_by(CandidateRoundResult.result_status)
        )
        res_counts = await db.execute(count_stmt)
        counts = {row[0]: row[1] for row in res_counts.all()}

        return cls._format_round_response(round_obj, counts)

    @classmethod
    async def get_student_rounds_timeline(
        cls,
        db: AsyncSession,
        drive_id: int,
        student_user_id: int,
    ) -> StudentDriveTimelineResponse:
        stud_stmt = select(StudentProfile).where(StudentProfile.user_id == student_user_id)
        res_stud = await db.execute(stud_stmt)
        student = res_stud.scalars().first()
        if not student:
            raise NotFoundException("Student profile not found")

        drive_stmt = (
            select(PlacementDrive)
            .where(PlacementDrive.id == drive_id)
            .options(selectinload(PlacementDrive.company))
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found")

        app_stmt = select(Application).where(
            Application.drive_id == drive_id,
            Application.student_id == student.id,
        )
        res_app = await db.execute(app_stmt)
        application = res_app.scalars().first()

        rounds_stmt = (
            select(RecruitmentRound)
            .where(RecruitmentRound.drive_id == drive_id)
            .order_by(RecruitmentRound.round_number)
        )
        res_rounds = await db.execute(rounds_stmt)
        rounds = res_rounds.scalars().all()

        app_results_map: Dict[int, CandidateRoundResult] = {}
        if application:
            cr_stmt = select(CandidateRoundResult).where(
                CandidateRoundResult.application_id == application.id
            )
            res_cr = await db.execute(cr_stmt)
            for cr in res_cr.scalars().all():
                app_results_map[cr.round_id] = cr

        items: List[StudentRoundTimelineItem] = []
        for r in rounds:
            cr = app_results_map.get(r.id)
            cand_status = cr.result_status if cr else ("NOT_REACHED" if application else None)
            att_status = cr.attendance_status if cr else "UNMARKED"
            score = float(cr.score) if (cr and cr.score is not None) else None
            feedback = cr.evaluator_feedback if cr else None

            items.append(
                StudentRoundTimelineItem(
                    round_id=r.id,
                    round_number=r.round_number,
                    name=r.name,
                    round_type=r.round_type,
                    description=r.description,
                    scheduled_date=r.scheduled_date,
                    start_time=r.start_time,
                    end_time=r.end_time,
                    venue_mode=r.venue_mode or "OFFLINE",
                    venue_location=r.venue_location,
                    meeting_link=r.meeting_link,
                    instructions=r.instructions,
                    round_status=r.status or "SCHEDULED",
                    candidate_status=cand_status,
                    attendance_status=att_status,
                    score=score,
                    evaluator_feedback=feedback,
                )
            )

        company_name = drive.company.legal_name if drive.company else "Company"

        return StudentDriveTimelineResponse(
            drive_id=drive.id,
            drive_title=drive.title,
            company_name=company_name,
            application_id=application.id if application else None,
            application_status=application.status if application else None,
            rounds=items,
        )

    @classmethod
    async def get_round_attendance_roster(
        cls,
        db: AsyncSession,
        drive_id: int,
        round_id: int,
        institution_id: int,
        user: User,
    ) -> RoundAttendanceRosterResponse:
        stmt = (
            select(RecruitmentRound)
            .where(
                RecruitmentRound.id == round_id,
                RecruitmentRound.drive_id == drive_id,
            )
            .options(selectinload(RecruitmentRound.drive))
        )
        res = await db.execute(stmt)
        round_obj = res.scalars().first()
        if not round_obj or round_obj.drive.institution_id != institution_id:
            raise NotFoundException("Recruitment round not found")

        await cls._check_recruiter_access(db, user, drive_id)

        # Ensure Round 1 includes all active applicants if any are missing
        if round_obj.round_number == 1:
            apps_stmt = select(Application.id).where(
                Application.drive_id == drive_id,
                Application.status.in_(["APPLIED", "SHORTLISTED", "IN_ASSESSMENT"]),
            )
            all_app_ids = set((await db.execute(apps_stmt)).scalars().all())
            existing_app_ids = set(
                (
                    await db.execute(
                        select(CandidateRoundResult.application_id).where(
                            CandidateRoundResult.round_id == round_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            missing = all_app_ids - existing_app_ids
            if missing:
                for app_id in missing:
                    db.add(
                        CandidateRoundResult(
                            round_id=round_obj.id,
                            application_id=app_id,
                            result_status="PENDING",
                            attendance_status="UNMARKED",
                        )
                    )
                await db.commit()
        elif round_obj.round_number > 1:
            # Sync candidates from Round N - 1 who were shortlisted (PASSED) and marked PRESENT
            prev_round_stmt = select(RecruitmentRound).where(
                RecruitmentRound.drive_id == drive_id,
                RecruitmentRound.round_number == round_obj.round_number - 1,
            )
            prev_round = (await db.execute(prev_round_stmt)).scalars().first()
            if prev_round:
                await cls._propagate_passed_and_present_candidates_to_next_round(
                    db=db,
                    drive_id=drive_id,
                    current_round_id=prev_round.id,
                    user_id=user.id,
                )
                await db.commit()

        cr_stmt = (
            select(CandidateRoundResult)
            .where(CandidateRoundResult.round_id == round_id)
            .options(
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.user),
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.department),
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.job_position),
                selectinload(CandidateRoundResult.marked_by),
            )
            .order_by(CandidateRoundResult.id)
        )
        res_cr = await db.execute(cr_stmt)
        results = res_cr.scalars().all()

        candidates: List[CandidateAttendanceItem] = []
        present = 0
        absent = 0
        excused = 0
        unmarked = 0

        for r in results:
            att = r.attendance_status or "UNMARKED"
            if att == "PRESENT":
                present += 1
            elif att == "ABSENT":
                absent += 1
            elif att == "EXCUSED":
                excused += 1
            else:
                unmarked += 1

            app = r.application
            stud = app.student if app else None
            user_rec = stud.user if stud else None
            dept = stud.department if stud else None
            marked_user = r.marked_by

            candidates.append(
                CandidateAttendanceItem(
                    result_id=r.id,
                    round_id=r.round_id,
                    application_id=r.application_id,
                    student_id=stud.id if stud else 0,
                    student_name=user_rec.full_name if user_rec else "Candidate",
                    roll_number=stud.roll_number if stud else "",
                    department_code=dept.code if dept else "GEN",
                    job_position_title=app.job_position.role_title if (app and app.job_position) else None,
                    attendance_status=att,
                    checked_in_at=r.checked_in_at,
                    marked_by_user_id=r.marked_by_user_id,
                    marked_by_name=marked_user.full_name if marked_user else None,
                    attendance_notes=r.attendance_notes,
                    score=float(r.score) if r.score is not None else None,
                    result_status=r.result_status,
                )
            )

        total = len(candidates)
        pct = (present / total * 100.0) if total > 0 else 0.0

        return RoundAttendanceRosterResponse(
            round_id=round_obj.id,
            round_number=round_obj.round_number,
            round_name=round_obj.name,
            round_type=round_obj.round_type,
            scheduled_date=round_obj.scheduled_date,
            start_time=round_obj.start_time,
            end_time=round_obj.end_time,
            venue_mode=round_obj.venue_mode or "OFFLINE",
            venue_location=round_obj.venue_location,
            meeting_link=round_obj.meeting_link,
            instructions=round_obj.instructions,
            total_candidates=total,
            present_count=present,
            absent_count=absent,
            excused_count=excused,
            unmarked_count=unmarked,
            turnout_percentage=round(pct, 1),
            candidates=candidates,
        )

    @classmethod
    async def update_candidate_attendance(
        cls,
        db: AsyncSession,
        drive_id: int,
        round_id: int,
        application_id: int,
        institution_id: int,
        user: User,
        payload: CandidateAttendanceUpdateRequest,
    ) -> CandidateAttendanceItem:
        await cls._check_recruiter_access(db, user, drive_id)

        stmt = (
            select(CandidateRoundResult)
            .where(
                CandidateRoundResult.round_id == round_id,
                CandidateRoundResult.application_id == application_id,
            )
            .options(
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.user),
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.department),
                selectinload(CandidateRoundResult.application)
                .selectinload(Application.job_position),
                selectinload(CandidateRoundResult.marked_by),
            )
        )
        res = await db.execute(stmt)
        result = res.scalars().first()
        if not result:
            raise NotFoundException("Candidate round entry not found")

        result.attendance_status = payload.attendance_status
        if payload.attendance_status == "PRESENT":
            result.checked_in_at = datetime.now(timezone.utc)
            if result.result_status == "ABSENT":
                result.result_status = "PENDING"
        elif payload.attendance_status == "ABSENT":
            result.result_status = "ABSENT"
        result.marked_by_user_id = user.id
        if payload.attendance_notes is not None:
            result.attendance_notes = payload.attendance_notes

        # Synchronize progression with next round
        await cls._propagate_passed_and_present_candidates_to_next_round(
            db=db,
            drive_id=drive_id,
            current_round_id=round_id,
            application_ids=[application_id],
            user_id=user.id,
        )

        await db.commit()
        await db.refresh(result)

        app = result.application
        stud = app.student if app else None
        user_rec = stud.user if stud else None
        dept = stud.department if stud else None

        return CandidateAttendanceItem(
            result_id=result.id,
            round_id=result.round_id,
            application_id=result.application_id,
            student_id=stud.id if stud else 0,
            student_name=user_rec.full_name if user_rec else "Candidate",
            roll_number=stud.roll_number if stud else "",
            department_code=dept.code if dept else "GEN",
            job_position_title=app.job_position.role_title if (app and app.job_position) else None,
            attendance_status=result.attendance_status,
            checked_in_at=result.checked_in_at,
            marked_by_user_id=result.marked_by_user_id,
            marked_by_name=user.full_name,
            attendance_notes=result.attendance_notes,
            score=float(result.score) if result.score is not None else None,
            result_status=result.result_status,
        )

    @classmethod
    async def bulk_update_attendance(
        cls,
        db: AsyncSession,
        drive_id: int,
        round_id: int,
        institution_id: int,
        user: User,
        payload: BulkAttendanceUpdateRequest,
    ) -> int:
        await cls._check_recruiter_access(db, user, drive_id)

        stmt = select(CandidateRoundResult).where(
            CandidateRoundResult.round_id == round_id,
            CandidateRoundResult.application_id.in_(payload.application_ids),
        )
        res = await db.execute(stmt)
        results = res.scalars().all()

        now = datetime.now(timezone.utc)
        count = 0
        for r in results:
            r.attendance_status = payload.attendance_status
            if payload.attendance_status == "PRESENT":
                r.checked_in_at = now
                if r.result_status == "ABSENT":
                    r.result_status = "PENDING"
            elif payload.attendance_status == "ABSENT":
                r.result_status = "ABSENT"
            r.marked_by_user_id = user.id
            if payload.attendance_notes is not None:
                r.attendance_notes = payload.attendance_notes
            count += 1

        # Synchronize progression with next round for affected candidates
        await cls._propagate_passed_and_present_candidates_to_next_round(
            db=db,
            drive_id=drive_id,
            current_round_id=round_id,
            application_ids=payload.application_ids,
            user_id=user.id,
        )

        await db.commit()
        return count


# Alias for backwards compatibility across modules
RecruitmentRoundService = RoundService



# Alias for backwards compatibility across modules
RecruitmentRoundService = RoundService