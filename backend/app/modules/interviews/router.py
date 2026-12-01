from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.interviews.schemas import (
    BulkAttendanceUpdateRequest,
    CandidateAttendanceUpdate,
    InterviewSessionCreate,
    InterviewSessionResponse,
    InterviewSessionUpdate,
    InterviewVenueCreate,
    InterviewVenueResponse,
    InterviewVenueUpdate,
    LiveAttendanceCockpitResponse,
    SessionCandidateAddRequest,
    SessionCandidateResponse,
    SessionConflictCheckRequest,
    SessionConflictCheckResponse,
    StudentSessionScheduleItem,
)
from app.modules.interviews.service import (
    add_candidates_to_session,
    bulk_mark_attendance,
    check_schedule_conflicts,
    create_session,
    create_venue,
    get_live_cockpit,
    get_session,
    get_student_schedule,
    list_sessions,
    list_venues,
    mark_candidate_attendance,
    update_session,
    update_venue,
)
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/interviews", tags=["Interviews & Attendance Cockpit"])


# ---------------------------------------------------------------------------
# Venues
# ---------------------------------------------------------------------------
@router.post(
    "/venues",
    response_model=StandardResponse[InterviewVenueResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create campus interview/test venue",
)
async def create_venue_endpoint(
    payload: InterviewVenueCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[InterviewVenueResponse]:
    res = await create_venue(db, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=res,
        message=f"Venue '{res.name}' created successfully",
    )


@router.get(
    "/venues",
    response_model=StandardResponse[List[InterviewVenueResponse]],
    summary="List all interview and test venues",
)
async def list_venues_endpoint(
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[InterviewVenueResponse]]:
    res = await list_venues(db, tenant.id, is_active=is_active)
    return StandardResponse(success=True, data=res)


@router.put(
    "/venues/{venue_id}",
    response_model=StandardResponse[InterviewVenueResponse],
    summary="Update interview venue details",
)
async def update_venue_endpoint(
    venue_id: int,
    payload: InterviewVenueUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[InterviewVenueResponse]:
    res = await update_venue(db, tenant.id, venue_id, payload)
    return StandardResponse(
        success=True,
        data=res,
        message=f"Venue '{res.name}' updated successfully",
    )


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------
@router.post(
    "/sessions",
    response_model=StandardResponse[InterviewSessionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create recruitment process or interview session block",
)
async def create_session_endpoint(
    payload: InterviewSessionCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[InterviewSessionResponse]:
    res = await create_session(db, tenant.id, payload, current_user)
    return StandardResponse(
        success=True,
        data=res,
        message=f"Session '{res.session_title}' created successfully",
    )


@router.get(
    "/sessions",
    response_model=StandardResponse[List[InterviewSessionResponse]],
    summary="List recruitment sessions with live aggregate stats",
)
async def list_sessions_endpoint(
    drive_id: Optional[int] = Query(None, description="Filter by placement drive"),
    session_type: Optional[str] = Query(None, description="Filter by session type"),
    session_date: Optional[date] = Query(None, description="Filter by date"),
    status: Optional[str] = Query(None, description="Filter by status"),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[InterviewSessionResponse]]:
    res = await list_sessions(
        db=db,
        institution_id=tenant.id,
        current_user=current_user,
        drive_id=drive_id,
        session_type=session_type,
        session_date=session_date,
        status=status,
    )
    return StandardResponse(success=True, data=res)


@router.get(
    "/sessions/{session_id}",
    response_model=StandardResponse[InterviewSessionResponse],
    summary="Get single recruitment session by ID",
)
async def get_session_endpoint(
    session_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[InterviewSessionResponse]:
    res = await get_session(db, tenant.id, session_id, current_user)
    return StandardResponse(success=True, data=res)


@router.put(
    "/sessions/{session_id}",
    response_model=StandardResponse[InterviewSessionResponse],
    summary="Update recruitment session settings",
)
async def update_session_endpoint(
    session_id: int,
    payload: InterviewSessionUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[InterviewSessionResponse]:
    res = await update_session(db, tenant.id, session_id, payload, current_user)
    return StandardResponse(
        success=True,
        data=res,
        message=f"Session '{res.session_title}' updated successfully",
    )


@router.post(
    "/sessions/{session_id}/candidates",
    response_model=StandardResponse[dict],
    summary="Add candidates to interview/recruitment session queue",
)
async def add_candidates_endpoint(
    session_id: int,
    payload: SessionCandidateAddRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[dict]:
    added = await add_candidates_to_session(
        db, tenant.id, session_id, payload.application_ids, current_user
    )
    return StandardResponse(
        success=True,
        data={"added_count": added},
        message=f"Added {added} candidate(s) to the session queue",
    )


# ---------------------------------------------------------------------------
# Live Attendance Cockpit
# ---------------------------------------------------------------------------
@router.get(
    "/sessions/{session_id}/cockpit",
    response_model=StandardResponse[LiveAttendanceCockpitResponse],
    summary="Live Attendance Marking Cockpit for session with real-time statistics",
)
async def get_live_cockpit_endpoint(
    session_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[LiveAttendanceCockpitResponse]:
    res = await get_live_cockpit(db, tenant.id, session_id, current_user)
    return StandardResponse(success=True, data=res)


@router.put(
    "/candidates/{candidate_id}/attendance",
    response_model=StandardResponse[SessionCandidateResponse],
    summary="Mark individual candidate attendance with 1-click status update",
)
async def mark_candidate_attendance_endpoint(
    candidate_id: int,
    payload: CandidateAttendanceUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[SessionCandidateResponse]:
    res = await mark_candidate_attendance(
        db, tenant.id, candidate_id, payload, current_user
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Candidate {res.roll_number} attendance marked as {res.attendance_status}",
    )


@router.post(
    "/sessions/{session_id}/bulk-attendance",
    response_model=StandardResponse[dict],
    summary="Bulk mark attendance for mass events (Pre-Placement Talk, Online Tests, etc.)",
)
async def bulk_mark_attendance_endpoint(
    session_id: int,
    payload: BulkAttendanceUpdateRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[dict]:
    updated = await bulk_mark_attendance(
        db, tenant.id, session_id, payload, current_user
    )
    return StandardResponse(
        success=True,
        data={"updated_count": updated},
        message=f"Successfully marked {updated} candidate(s) as {payload.attendance_status}",
    )


# ---------------------------------------------------------------------------
# Scheduling Conflict Engine
# ---------------------------------------------------------------------------
@router.post(
    "/conflicts/check",
    response_model=StandardResponse[SessionConflictCheckResponse],
    summary="Check student and venue scheduling conflicts across concurrent drives",
)
async def check_conflicts_endpoint(
    payload: SessionConflictCheckRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[SessionConflictCheckResponse]:
    res = await check_schedule_conflicts(db, tenant.id, payload)
    return StandardResponse(success=True, data=res)


# ---------------------------------------------------------------------------
# Student Personal Schedule
# ---------------------------------------------------------------------------
@router.get(
    "/my-schedule",
    response_model=StandardResponse[List[StudentSessionScheduleItem]],
    summary="Get authenticated student's personalized recruitment and interview schedule",
)
async def get_my_schedule_endpoint(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[StudentSessionScheduleItem]]:
    res = await get_student_schedule(db, tenant.id, current_user)
    return StandardResponse(success=True, data=res)