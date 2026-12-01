from datetime import date, datetime, timezone
from typing import List, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
)
from app.core.permissions import UserRole
from app.modules.applications.models import Application
from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.drives.models import DriveRecruiter, PlacementDrive
from app.modules.interviews.models import (
    InterviewCandidate,
    InterviewPanelist,
    InterviewSession,
    InterviewVenue,
)
from app.modules.interviews.schemas import (
    BulkAttendanceUpdateRequest,
    CandidateAttendanceUpdate,
    ConflictItem,
    InterviewPanelistCreate,
    InterviewSessionCreate,
    InterviewSessionResponse,
    InterviewSessionUpdate,
    InterviewVenueCreate,
    InterviewVenueResponse,
    InterviewVenueUpdate,
    LiveAttendanceCockpitResponse,
    LiveAttendanceStats,
    SessionCandidateResponse,
    SessionConflictCheckRequest,
    SessionConflictCheckResponse,
    StudentSessionScheduleItem,
)
from app.modules.rounds.models import CandidateRoundResult, RecruitmentRound
from app.modules.students.models import StudentProfile


async def verify_recruiter_drive_access(
    db: AsyncSession, drive_id: int, user: User
) -> None:
    if user.role == UserRole.RECRUITER or str(user.role) == "RECRUITER":
        assignment = await db.scalar(
            select(DriveRecruiter).where(
                DriveRecruiter.drive_id == drive_id,
                DriveRecruiter.recruiter_user_id == user.id,
            )
        )
        if not assignment:
            raise ForbiddenException(
                "You are not assigned to manage this placement drive"
            )


# ---------------------------------------------------------------------------
# Venues
# ---------------------------------------------------------------------------
async def create_venue(
    db: AsyncSession, institution_id: int, venue_in: InterviewVenueCreate
) -> InterviewVenueResponse:
    existing = await db.scalar(
        select(InterviewVenue).where(
            InterviewVenue.institution_id == institution_id,
            func.lower(InterviewVenue.name) == venue_in.name.lower().strip(),
        )
    )
    if existing:
        raise ConflictException(f"A venue named '{venue_in.name}' already exists")

    venue = InterviewVenue(
        institution_id=institution_id,
        name=venue_in.name.strip(),
        building=venue_in.building.strip() if venue_in.building else None,
        capacity=venue_in.capacity,
        is_active=True,
    )
    db.add(venue)
    await db.commit()
    await db.refresh(venue)
    return InterviewVenueResponse.model_validate(venue)


async def list_venues(
    db: AsyncSession, institution_id: int, is_active: Optional[bool] = None
) -> List[InterviewVenueResponse]:
    query = select(InterviewVenue).where(InterviewVenue.institution_id == institution_id)
    if is_active is not None:
        query = query.where(InterviewVenue.is_active == is_active)
    query = query.order_by(InterviewVenue.name.asc())
    venues = (await db.scalars(query)).all()
    return [InterviewVenueResponse.model_validate(v) for v in venues]


async def update_venue(
    db: AsyncSession, institution_id: int, venue_id: int, update_in: InterviewVenueUpdate
) -> InterviewVenueResponse:
    venue = await db.scalar(
        select(InterviewVenue).where(
            InterviewVenue.id == venue_id,
            InterviewVenue.institution_id == institution_id,
        )
    )
    if not venue:
        raise NotFoundException("Venue not found")

    if update_in.name is not None:
        venue.name = update_in.name.strip()
    if update_in.building is not None:
        venue.building = update_in.building.strip()
    if update_in.capacity is not None:
        venue.capacity = update_in.capacity
    if update_in.is_active is not None:
        venue.is_active = update_in.is_active

    await db.commit()
    await db.refresh(venue)
    return InterviewVenueResponse.model_validate(venue)


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------
def _compute_candidate_counts(candidates: List[InterviewCandidate]) -> dict:
    scheduled = 0
    checked_in = 0
    in_interview = 0
    completed = 0
    absent = 0

    for c in candidates:
        if c.attendance_status == "SCHEDULED":
            scheduled += 1
        elif c.attendance_status == "CHECKED_IN":
            checked_in += 1
        elif c.attendance_status == "IN_INTERVIEW":
            in_interview += 1
        elif c.attendance_status == "COMPLETED":
            completed += 1
        elif c.attendance_status == "ABSENT":
            absent += 1

    return {
        "total_candidates": len(candidates),
        "scheduled_count": scheduled,
        "checked_in_count": checked_in,
        "in_interview_count": in_interview,
        "completed_count": completed,
        "absent_count": absent,
    }


def _build_session_response(session: InterviewSession) -> InterviewSessionResponse:
    counts = _compute_candidate_counts(session.candidates)
    return InterviewSessionResponse(
        id=session.id,
        institution_id=session.institution_id,
        drive_id=session.drive_id,
        drive_title=session.drive.title if session.drive else "Unknown Drive",
        company_name=(session.drive.company.trade_name or session.drive.company.legal_name) if session.drive and session.drive.company else "Unknown Company",
        round_id=session.round_id,
        round_name=session.round.name if session.round else None,
        venue_id=session.venue_id,
        venue_name=session.venue.name if session.venue else None,
        session_title=session.session_title,
        session_type=session.session_type,
        session_date=session.session_date,
        session_window=session.session_window,
        window_start=session.window_start,
        window_end=session.window_end,
        interview_mode=session.interview_mode,
        meeting_link=session.meeting_link,
        status=session.status,
        instructions=session.instructions,
        total_candidates=counts["total_candidates"],
        scheduled_count=counts["scheduled_count"],
        checked_in_count=counts["checked_in_count"],
        in_interview_count=counts["in_interview_count"],
        completed_count=counts["completed_count"],
        absent_count=counts["absent_count"],
        created_at=session.created_at,
    )


async def create_session(
    db: AsyncSession,
    institution_id: int,
    session_in: InterviewSessionCreate,
    current_user: User,
) -> InterviewSessionResponse:
    drive = await db.scalar(
        select(PlacementDrive)
        .where(
            PlacementDrive.id == session_in.drive_id,
            PlacementDrive.institution_id == institution_id,
        )
        .options(selectinload(PlacementDrive.company))
    )
    if not drive:
        raise NotFoundException("Placement drive not found")

    await verify_recruiter_drive_access(db, drive.id, current_user)

    round_obj = None
    if session_in.round_id:
        round_obj = await db.scalar(
            select(RecruitmentRound).where(
                RecruitmentRound.id == session_in.round_id,
                RecruitmentRound.drive_id == drive.id,
            )
        )
        if not round_obj:
            raise NotFoundException("Recruitment round not found for this drive")

    venue = None
    if session_in.venue_id:
        venue = await db.scalar(
            select(InterviewVenue).where(
                InterviewVenue.id == session_in.venue_id,
                InterviewVenue.institution_id == institution_id,
            )
        )
        if not venue:
            raise NotFoundException("Interview venue not found")

    session = InterviewSession(
        institution_id=institution_id,
        drive_id=drive.id,
        round_id=session_in.round_id,
        venue_id=session_in.venue_id,
        session_title=session_in.session_title.strip(),
        session_type=session_in.session_type,
        session_date=session_in.session_date,
        session_window=session_in.session_window,
        window_start=session_in.window_start,
        window_end=session_in.window_end,
        interview_mode=session_in.interview_mode,
        meeting_link=session_in.meeting_link,
        status="SCHEDULED",
        instructions=session_in.instructions,
    )
    db.add(session)
    await db.flush()

    if session_in.panelists:
        for p in session_in.panelists:
            panelist = InterviewPanelist(
                session_id=session.id,
                user_id=p.user_id,
                panelist_name=p.panelist_name.strip(),
                panelist_email=p.panelist_email.strip() if p.panelist_email else None,
                role_description=p.role_description.strip() if p.role_description else None,
            )
            db.add(panelist)

    if session_in.initial_application_ids:
        app_records = (
            await db.scalars(
                select(Application).where(
                    Application.id.in_(session_in.initial_application_ids),
                    Application.drive_id == drive.id,
                )
            )
        ).all()
        app_map = {a.id: a for a in app_records}

        order = 1
        for app_id in session_in.initial_application_ids:
            if app_id in app_map:
                cand = InterviewCandidate(
                    session_id=session.id,
                    application_id=app_id,
                    queue_order=order,
                    attendance_status="SCHEDULED",
                )
                db.add(cand)
                order += 1

    await db.commit()

    loaded_session = await db.scalar(
        select(InterviewSession)
        .where(InterviewSession.id == session.id)
        .options(
            selectinload(InterviewSession.drive).selectinload(PlacementDrive.company),
            selectinload(InterviewSession.round),
            selectinload(InterviewSession.venue),
            selectinload(InterviewSession.candidates),
        )
    )
    return _build_session_response(loaded_session)


async def list_sessions(
    db: AsyncSession,
    institution_id: int,
    current_user: User,
    drive_id: Optional[int] = None,
    session_type: Optional[str] = None,
    session_date: Optional[date] = None,
    status: Optional[str] = None,
) -> List[InterviewSessionResponse]:
    query = (
        select(InterviewSession)
        .where(InterviewSession.institution_id == institution_id)
        .options(
            selectinload(InterviewSession.drive).selectinload(PlacementDrive.company),
            selectinload(InterviewSession.round),
            selectinload(InterviewSession.venue),
            selectinload(InterviewSession.candidates),
        )
    )

    if current_user.role == UserRole.RECRUITER or str(current_user.role) == "RECRUITER":
        assigned_drives = (
            await db.scalars(
                select(DriveRecruiter.drive_id).where(
                    DriveRecruiter.recruiter_user_id == current_user.id
                )
            )
        ).all()
        query = query.where(InterviewSession.drive_id.in_(assigned_drives))

    if drive_id:
        query = query.where(InterviewSession.drive_id == drive_id)
    if session_type:
        query = query.where(InterviewSession.session_type == session_type)
    if session_date:
        query = query.where(InterviewSession.session_date == session_date)
    if status:
        query = query.where(InterviewSession.status == status)

    query = query.order_by(InterviewSession.session_date.desc(), InterviewSession.id.desc())
    sessions = (await db.scalars(query)).all()
    return [_build_session_response(s) for s in sessions]


async def get_session(
    db: AsyncSession, institution_id: int, session_id: int, current_user: User
) -> InterviewSessionResponse:
    session = await db.scalar(
        select(InterviewSession)
        .where(
            InterviewSession.id == session_id,
            InterviewSession.institution_id == institution_id,
        )
        .options(
            selectinload(InterviewSession.drive).selectinload(PlacementDrive.company),
            selectinload(InterviewSession.round),
            selectinload(InterviewSession.venue),
            selectinload(InterviewSession.candidates),
        )
    )
    if not session:
        raise NotFoundException("Interview session not found")

    await verify_recruiter_drive_access(db, session.drive_id, current_user)
    return _build_session_response(session)


async def update_session(
    db: AsyncSession,
    institution_id: int,
    session_id: int,
    update_in: InterviewSessionUpdate,
    current_user: User,
) -> InterviewSessionResponse:
    session = await db.scalar(
        select(InterviewSession)
        .where(
            InterviewSession.id == session_id,
            InterviewSession.institution_id == institution_id,
        )
        .options(
            selectinload(InterviewSession.drive).selectinload(PlacementDrive.company),
            selectinload(InterviewSession.round),
            selectinload(InterviewSession.venue),
            selectinload(InterviewSession.candidates),
        )
    )
    if not session:
        raise NotFoundException("Interview session not found")

    await verify_recruiter_drive_access(db, session.drive_id, current_user)

    if update_in.venue_id is not None:
        if update_in.venue_id > 0:
            venue = await db.scalar(
                select(InterviewVenue).where(
                    InterviewVenue.id == update_in.venue_id,
                    InterviewVenue.institution_id == institution_id,
                )
            )
            if not venue:
                raise NotFoundException("Venue not found")
            session.venue_id = update_in.venue_id
        else:
            session.venue_id = None

    if update_in.session_title is not None:
        session.session_title = update_in.session_title.strip()
    if update_in.session_date is not None:
        session.session_date = update_in.session_date
    if update_in.session_window is not None:
        session.session_window = update_in.session_window
    if update_in.window_start is not None:
        session.window_start = update_in.window_start
    if update_in.window_end is not None:
        session.window_end = update_in.window_end
    if update_in.interview_mode is not None:
        session.interview_mode = update_in.interview_mode
    if update_in.meeting_link is not None:
        session.meeting_link = update_in.meeting_link
    if update_in.status is not None:
        session.status = update_in.status
    if update_in.instructions is not None:
        session.instructions = update_in.instructions

    await db.commit()
    await db.refresh(session)
    return _build_session_response(session)


# ---------------------------------------------------------------------------
# Candidate Management in Session
# ---------------------------------------------------------------------------
async def add_candidates_to_session(
    db: AsyncSession,
    institution_id: int,
    session_id: int,
    application_ids: List[int],
    current_user: User,
) -> int:
    session = await db.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.institution_id == institution_id,
        )
    )
    if not session:
        raise NotFoundException("Interview session not found")

    await verify_recruiter_drive_access(db, session.drive_id, current_user)

    existing_candidate_apps = set(
        (
            await db.scalars(
                select(InterviewCandidate.application_id).where(
                    InterviewCandidate.session_id == session_id
                )
            )
        ).all()
    )

    max_order = await db.scalar(
        select(func.coalesce(func.max(InterviewCandidate.queue_order), 0)).where(
            InterviewCandidate.session_id == session_id
        )
    )

    valid_applications = (
        await db.scalars(
            select(Application).where(
                Application.id.in_(application_ids),
                Application.drive_id == session.drive_id,
            )
        )
    ).all()

    added_count = 0
    next_order = max_order + 1
    for app in valid_applications:
        if app.id not in existing_candidate_apps:
            cand = InterviewCandidate(
                session_id=session.id,
                application_id=app.id,
                queue_order=next_order,
                attendance_status="SCHEDULED",
            )
            db.add(cand)
            existing_candidate_apps.add(app.id)
            next_order += 1
            added_count += 1

    await db.commit()
    return added_count


# ---------------------------------------------------------------------------
# Live Attendance Marking Cockpit
# ---------------------------------------------------------------------------
async def get_live_cockpit(
    db: AsyncSession, institution_id: int, session_id: int, current_user: User
) -> LiveAttendanceCockpitResponse:
    session = await db.scalar(
        select(InterviewSession)
        .where(
            InterviewSession.id == session_id,
            InterviewSession.institution_id == institution_id,
        )
        .options(
            selectinload(InterviewSession.drive).selectinload(PlacementDrive.company),
            selectinload(InterviewSession.round),
            selectinload(InterviewSession.venue),
            selectinload(InterviewSession.candidates),
        )
    )
    if not session:
        raise NotFoundException("Interview session not found")

    await verify_recruiter_drive_access(db, session.drive_id, current_user)

    candidate_records = (
        await db.scalars(
            select(InterviewCandidate)
            .where(InterviewCandidate.session_id == session_id)
            .options(
                selectinload(InterviewCandidate.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.user),
                selectinload(InterviewCandidate.application)
                .selectinload(Application.student)
                .selectinload(StudentProfile.department),
                selectinload(InterviewCandidate.marked_by),
            )
            .order_by(InterviewCandidate.queue_order.asc(), InterviewCandidate.id.asc())
        )
    ).all()

    candidate_items: List[SessionCandidateResponse] = []
    scheduled_c = 0
    checked_in_c = 0
    in_interview_c = 0
    completed_c = 0
    absent_c = 0

    for c in candidate_records:
        if c.attendance_status == "SCHEDULED":
            scheduled_c += 1
        elif c.attendance_status == "CHECKED_IN":
            checked_in_c += 1
        elif c.attendance_status == "IN_INTERVIEW":
            in_interview_c += 1
        elif c.attendance_status == "COMPLETED":
            completed_c += 1
        elif c.attendance_status == "ABSENT":
            absent_c += 1

        student = c.application.student if c.application else None
        st_user = student.user if student else None
        dept = student.department if student else None
        student_name = st_user.full_name if st_user else "Unknown"
        roll_number = student.roll_number if student else "N/A"
        dept_name = dept.name if dept else None

        marked_name = c.marked_by.full_name if c.marked_by else None

        candidate_items.append(
            SessionCandidateResponse(
                id=c.id,
                session_id=c.session_id,
                application_id=c.application_id,
                student_id=student.id if student else 0,
                student_name=student_name,
                roll_number=roll_number,
                department_name=dept_name,
                queue_order=c.queue_order,
                attendance_status=c.attendance_status,
                checked_in_at=c.checked_in_at,
                interview_started_at=c.interview_started_at,
                interview_completed_at=c.interview_completed_at,
                notes=c.notes,
                marked_by_name=marked_name,
            )
        )

    stats = LiveAttendanceStats(
        total_candidates=len(candidate_records),
        scheduled_count=scheduled_c,
        checked_in_count=checked_in_c,
        in_interview_count=in_interview_c,
        completed_count=completed_c,
        absent_count=absent_c,
    )

    return LiveAttendanceCockpitResponse(
        session=_build_session_response(session),
        stats=stats,
        candidates=candidate_items,
    )


async def mark_candidate_attendance(
    db: AsyncSession,
    institution_id: int,
    candidate_id: int,
    update_in: CandidateAttendanceUpdate,
    current_user: User,
) -> SessionCandidateResponse:
    cand = await db.scalar(
        select(InterviewCandidate)
        .join(InterviewSession)
        .where(
            InterviewCandidate.id == candidate_id,
            InterviewSession.institution_id == institution_id,
        )
        .options(
            selectinload(InterviewCandidate.session),
            selectinload(InterviewCandidate.application)
            .selectinload(Application.student)
            .selectinload(StudentProfile.user),
            selectinload(InterviewCandidate.application)
            .selectinload(Application.student)
            .selectinload(StudentProfile.department),
            selectinload(InterviewCandidate.marked_by),
        )
    )
    if not cand:
        raise NotFoundException("Candidate not found in session")

    await verify_recruiter_drive_access(db, cand.session.drive_id, current_user)

    now = datetime.now(timezone.utc)
    new_status = update_in.attendance_status

    if new_status == "CHECKED_IN":
        if not cand.checked_in_at:
            cand.checked_in_at = now
    elif new_status == "IN_INTERVIEW":
        if not cand.checked_in_at:
            cand.checked_in_at = now
        if not cand.interview_started_at:
            cand.interview_started_at = now
        # Update application status if in interview mode
        if cand.application and cand.application.status not in (
            "OFFER_ACCEPTED",
            "SELECTED",
            "REJECTED",
        ):
            cand.application.status = "IN_INTERVIEW"
    elif new_status == "COMPLETED":
        if not cand.interview_completed_at:
            cand.interview_completed_at = now

    cand.attendance_status = new_status
    cand.attendance_marked_by_user_id = current_user.id
    if update_in.notes is not None:
        cand.notes = update_in.notes

    # Sync with CandidateRoundResult if round is linked
    if cand.session.round_id:
        round_result = await db.scalar(
            select(CandidateRoundResult).where(
                CandidateRoundResult.round_id == cand.session.round_id,
                CandidateRoundResult.application_id == cand.application_id,
            )
        )
        if round_result:
            if new_status == "ABSENT":
                round_result.result_status = "ABSENT"
                round_result.reviewed_by_user_id = current_user.id
            elif round_result.result_status == "ABSENT" and new_status != "ABSENT":
                round_result.result_status = "PENDING"

    await db.commit()
    await db.refresh(cand)

    student = cand.application.student if cand.application else None
    st_user = student.user if student else None
    dept = student.department if student else None
    marked_name = current_user.full_name

    return SessionCandidateResponse(
        id=cand.id,
        session_id=cand.session_id,
        application_id=cand.application_id,
        student_id=student.id if student else 0,
        student_name=st_user.full_name if st_user else "Unknown",
        roll_number=student.roll_number if student else "N/A",
        department_name=dept.name if dept else None,
        queue_order=cand.queue_order,
        attendance_status=cand.attendance_status,
        checked_in_at=cand.checked_in_at,
        interview_started_at=cand.interview_started_at,
        interview_completed_at=cand.interview_completed_at,
        notes=cand.notes,
        marked_by_name=marked_name,
    )


async def bulk_mark_attendance(
    db: AsyncSession,
    institution_id: int,
    session_id: int,
    bulk_in: BulkAttendanceUpdateRequest,
    current_user: User,
) -> int:
    session = await db.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.institution_id == institution_id,
        )
    )
    if not session:
        raise NotFoundException("Interview session not found")

    await verify_recruiter_drive_access(db, session.drive_id, current_user)

    candidates = (
        await db.scalars(
            select(InterviewCandidate)
            .where(
                InterviewCandidate.session_id == session_id,
                InterviewCandidate.id.in_(bulk_in.candidate_ids),
            )
            .options(selectinload(InterviewCandidate.application))
        )
    ).all()

    now = datetime.now(timezone.utc)
    new_status = bulk_in.attendance_status
    updated_count = 0

    for cand in candidates:
        if new_status == "CHECKED_IN":
            if not cand.checked_in_at:
                cand.checked_in_at = now
        elif new_status == "IN_INTERVIEW":
            if not cand.checked_in_at:
                cand.checked_in_at = now
            if not cand.interview_started_at:
                cand.interview_started_at = now
        elif new_status == "COMPLETED":
            if not cand.interview_completed_at:
                cand.interview_completed_at = now

        cand.attendance_status = new_status
        cand.attendance_marked_by_user_id = current_user.id
        if bulk_in.notes is not None:
            cand.notes = bulk_in.notes

        # Sync with CandidateRoundResult if round is linked
        if session.round_id:
            round_result = await db.scalar(
                select(CandidateRoundResult).where(
                    CandidateRoundResult.round_id == session.round_id,
                    CandidateRoundResult.application_id == cand.application_id,
                )
            )
            if round_result:
                if new_status == "ABSENT":
                    round_result.result_status = "ABSENT"
                    round_result.reviewed_by_user_id = current_user.id
                elif round_result.result_status == "ABSENT" and new_status != "ABSENT":
                    round_result.result_status = "PENDING"

        updated_count += 1

    await db.commit()
    return updated_count


# ---------------------------------------------------------------------------
# Conflict Detection Engine
# ---------------------------------------------------------------------------
async def check_schedule_conflicts(
    db: AsyncSession,
    institution_id: int,
    req: SessionConflictCheckRequest,
) -> SessionConflictCheckResponse:
    conflicts: List[ConflictItem] = []

    # 1. Candidate overlap check across students
    if req.candidate_application_ids:
        target_student_ids = (
            await db.scalars(
                select(Application.student_id).where(
                    Application.id.in_(req.candidate_application_ids)
                )
            )
        ).all()

        if target_student_ids:
            overlap_conditions = [
                InterviewSession.session_date == req.session_date,
                InterviewSession.status != "CANCELLED",
                InterviewSession.institution_id == institution_id,
            ]
            if req.exclude_session_id:
                overlap_conditions.append(InterviewSession.id != req.exclude_session_id)

            # Check window overlap: matching window, or either is FULL_DAY
            if req.session_window != "FULL_DAY":
                overlap_conditions.append(
                    InterviewSession.session_window.in_([req.session_window, "FULL_DAY"])
                )

            overlapping_cands = (
                await db.scalars(
                    select(InterviewCandidate)
                    .join(InterviewSession)
                    .join(Application, InterviewCandidate.application_id == Application.id)
                    .where(
                        *overlap_conditions,
                        Application.student_id.in_(target_student_ids),
                    )
                    .options(
                        selectinload(InterviewCandidate.session).selectinload(InterviewSession.drive),
                        selectinload(InterviewCandidate.application)
                        .selectinload(Application.student)
                        .selectinload(StudentProfile.user),
                    )
                )
            ).all()

            for cand in overlapping_cands:
                student = cand.application.student if cand.application else None
                user = student.user if student else None
                student_name = user.full_name if user else "Student"
                roll = student.roll_number if student else "N/A"
                drive_title = cand.session.drive.title if cand.session.drive else "Drive"

                conflicts.append(
                    ConflictItem(
                        conflict_type="STUDENT_OVERLAP",
                        details=(
                            f"Student {student_name} ({roll}) is already scheduled in session "
                            f"'{cand.session.session_title}' for drive '{drive_title}' during {cand.session.session_window} window."
                        ),
                        student_id=student.id if student else None,
                        student_name=student_name,
                        roll_number=roll,
                        conflicting_session_id=cand.session.id,
                        conflicting_session_title=cand.session.session_title,
                        conflicting_drive_title=drive_title,
                    )
                )

    # 2. Venue overlap check
    if req.venue_id:
        venue_conds = [
            InterviewSession.venue_id == req.venue_id,
            InterviewSession.session_date == req.session_date,
            InterviewSession.status != "CANCELLED",
            InterviewSession.institution_id == institution_id,
        ]
        if req.exclude_session_id:
            venue_conds.append(InterviewSession.id != req.exclude_session_id)

        if req.session_window != "FULL_DAY":
            venue_conds.append(
                InterviewSession.session_window.in_([req.session_window, "FULL_DAY"])
            )

        venue_sessions = (
            await db.scalars(
                select(InterviewSession)
                .where(*venue_conds)
                .options(selectinload(InterviewSession.drive))
            )
        ).all()

        for vs in venue_sessions:
            d_title = vs.drive.title if vs.drive else "Drive"
            conflicts.append(
                ConflictItem(
                    conflict_type="VENUE_OVERLAP",
                    details=(
                        f"Venue is already booked by session '{vs.session_title}' "
                        f"for drive '{d_title}' during {vs.session_window} window."
                    ),
                    conflicting_session_id=vs.id,
                    conflicting_session_title=vs.session_title,
                    conflicting_drive_title=d_title,
                )
            )

    return SessionConflictCheckResponse(
        has_conflict=len(conflicts) > 0,
        conflicts=conflicts,
    )


# ---------------------------------------------------------------------------
# Student Personal Schedule
# ---------------------------------------------------------------------------
async def get_student_schedule(
    db: AsyncSession, institution_id: int, current_user: User
) -> List[StudentSessionScheduleItem]:
    profile = await db.scalar(
        select(StudentProfile).where(
            StudentProfile.user_id == current_user.id,
            StudentProfile.institution_id == institution_id,
        )
    )
    if not profile:
        return []

    cands = (
        await db.scalars(
            select(InterviewCandidate)
            .join(InterviewSession)
            .join(Application, InterviewCandidate.application_id == Application.id)
            .where(
                Application.student_id == profile.id,
                InterviewSession.institution_id == institution_id,
            )
            .options(
                selectinload(InterviewCandidate.session)
                .selectinload(InterviewSession.drive)
                .selectinload(PlacementDrive.company),
                selectinload(InterviewCandidate.session).selectinload(InterviewSession.round),
                selectinload(InterviewCandidate.session).selectinload(InterviewSession.venue),
            )
            .order_by(InterviewSession.session_date.asc(), InterviewCandidate.queue_order.asc())
        )
    ).all()

    items: List[StudentSessionScheduleItem] = []
    for c in cands:
        sess = c.session
        drive = sess.drive
        comp = drive.company if drive else None
        venue = sess.venue
        rnd = sess.round

        items.append(
            StudentSessionScheduleItem(
                candidate_id=c.id,
                session_id=sess.id,
                drive_id=drive.id if drive else 0,
                drive_title=drive.title if drive else "Unknown Drive",
                company_name=(comp.trade_name or comp.legal_name) if comp else "Unknown Company",
                round_name=rnd.name if rnd else None,
                session_title=sess.session_title,
                session_type=sess.session_type,
                session_date=sess.session_date,
                session_window=sess.session_window,
                window_start=sess.window_start,
                window_end=sess.window_end,
                interview_mode=sess.interview_mode,
                meeting_link=sess.meeting_link,
                venue_name=venue.name if venue else None,
                venue_building=venue.building if venue else None,
                instructions=sess.instructions,
                queue_order=c.queue_order,
                attendance_status=c.attendance_status,
                checked_in_at=c.checked_in_at,
            )
        )

    return items