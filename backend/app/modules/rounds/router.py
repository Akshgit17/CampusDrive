from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.rounds.schemas import (
    BulkAttendanceUpdateRequest,
    BulkScoreImportResult,
    CandidateAttendanceItem,
    CandidateAttendanceUpdateRequest,
    CandidateRoundResultResponse,
    CandidateRoundResultUpdate,
    RecruitmentRoundCreate,
    RecruitmentRoundResponse,
    RecruitmentRoundUpdate,
    RoundAttendanceRosterResponse,
    StudentDriveTimelineResponse,
)
from app.modules.rounds.service import RoundService
from app.shared.serializers import StandardResponse

router = APIRouter(tags=["Recruitment Rounds & Progression"])


@router.post(
    "/drives/{drive_id}/rounds",
    response_model=StandardResponse[RecruitmentRoundResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create sequential recruitment round for placement drive",
)
async def create_recruitment_round(
    drive_id: int,
    payload: RecruitmentRoundCreate,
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
) -> StandardResponse[RecruitmentRoundResponse]:
    round_res = await RoundService.create_round(
        db=db,
        drive_id=drive_id,
        institution_id=tenant.id,
        user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=round_res,
        message=f"Recruitment Round {payload.round_number} ({payload.name}) created successfully",
    )


@router.get(
    "/drives/{drive_id}/rounds",
    response_model=StandardResponse[List[RecruitmentRoundResponse]],
    summary="List all recruitment rounds for a placement drive with aggregate progression stats",
)
async def list_drive_rounds(
    drive_id: int,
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
) -> StandardResponse[List[RecruitmentRoundResponse]]:
    rounds = await RoundService.get_rounds_for_drive(
        db=db,
        drive_id=drive_id,
        institution_id=tenant.id,
        user=current_user,
    )
    return StandardResponse(
        success=True,
        data=rounds,
    )


@router.get(
    "/rounds/{round_id}/results",
    response_model=StandardResponse[List[CandidateRoundResultResponse]],
    summary="List candidate assessment results for a specific recruitment round",
)
async def get_round_results(
    round_id: int,
    status_filter: Optional[str] = Query(None, alias="status"),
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
) -> StandardResponse[List[CandidateRoundResultResponse]]:
    results = await RoundService.get_round_results(
        db=db,
        round_id=round_id,
        institution_id=tenant.id,
        user=current_user,
        status_filter=status_filter,
    )
    return StandardResponse(
        success=True,
        data=results,
    )


@router.put(
    "/rounds/results/{result_id}",
    response_model=StandardResponse[CandidateRoundResultResponse],
    summary="Evaluate candidate result for a round (score, pass/fail, feedback)",
)
async def update_candidate_result(
    result_id: int,
    payload: CandidateRoundResultUpdate,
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
) -> StandardResponse[CandidateRoundResultResponse]:
    res = await RoundService.update_candidate_result(
        db=db,
        result_id=result_id,
        institution_id=tenant.id,
        user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Candidate result marked as {payload.result_status}",
    )


@router.post(
    "/rounds/{round_id}/bulk-import",
    response_model=StandardResponse[BulkScoreImportResult],
    summary="Bulk import scores/cutoffs via CSV (auto-evaluates pass/fail and eliminates failing candidates)",
)
async def bulk_import_round_scores(
    round_id: int,
    file: UploadFile = File(...),
    cutoff_score: Optional[float] = Form(None),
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
) -> StandardResponse[BulkScoreImportResult]:
    content = await file.read()
    csv_text = content.decode("utf-8-sig", errors="ignore")

    import_result = await RoundService.bulk_import_scores_csv(
        db=db,
        round_id=round_id,
        institution_id=tenant.id,
        user=current_user,
        csv_text=csv_text,
        cutoff_score=cutoff_score,
    )
    return StandardResponse(
        success=True,
        data=import_result,
        message=f"Bulk score import completed. Processed: {import_result.success_count}/{import_result.total_rows}",
    )


@router.post(
    "/rounds/{round_id}/complete",
    response_model=StandardResponse[RecruitmentRoundResponse],
    summary="Complete recruitment round and automatically advance passing candidates to next round",
)
async def complete_recruitment_round(
    round_id: int,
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
) -> StandardResponse[RecruitmentRoundResponse]:
    completed_round = await RoundService.complete_round_and_seed_next(
        db=db,
        round_id=round_id,
        institution_id=tenant.id,
        user=current_user,
    )
    return StandardResponse(
        success=True,
        data=completed_round,
        message=f"Round {completed_round.round_number} marked completed and qualifying candidates progressed",
    )


@router.put(
    "/drives/{drive_id}/rounds/{round_id}",
    response_model=StandardResponse[RecruitmentRoundResponse],
    summary="Update recruitment round details, scheduling, venue, and instructions",
)
async def update_recruitment_round(
    drive_id: int,
    round_id: int,
    payload: RecruitmentRoundUpdate,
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
) -> StandardResponse[RecruitmentRoundResponse]:
    updated_round = await RoundService.update_round(
        db=db,
        drive_id=drive_id,
        round_id=round_id,
        institution_id=tenant.id,
        user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=updated_round,
        message=f"Round {updated_round.round_number} updated successfully",
    )


@router.get(
    "/drives/{drive_id}/my-rounds",
    response_model=StandardResponse[StudentDriveTimelineResponse],
    summary="Get sequential recruitment round timeline and candidate progress for logged-in student",
)
async def get_student_rounds(
    drive_id: int,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentDriveTimelineResponse]:
    timeline = await RoundService.get_student_rounds_timeline(
        db=db,
        drive_id=drive_id,
        student_user_id=current_user.id,
    )
    return StandardResponse(
        success=True,
        data=timeline,
    )


@router.get(
    "/drives/{drive_id}/rounds/{round_id}/attendance",
    response_model=StandardResponse[RoundAttendanceRosterResponse],
    summary="Get candidate attendance roster and turnout KPIs for a recruitment round",
)
async def get_round_attendance(
    drive_id: int,
    round_id: int,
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
) -> StandardResponse[RoundAttendanceRosterResponse]:
    roster = await RoundService.get_round_attendance_roster(
        db=db,
        drive_id=drive_id,
        round_id=round_id,
        institution_id=tenant.id,
        user=current_user,
    )
    return StandardResponse(
        success=True,
        data=roster,
    )


@router.put(
    "/drives/{drive_id}/rounds/{round_id}/attendance/{application_id}",
    response_model=StandardResponse[CandidateAttendanceItem],
    summary="Mark single candidate attendance status and check-in timestamp",
)
async def update_candidate_attendance(
    drive_id: int,
    round_id: int,
    application_id: int,
    payload: CandidateAttendanceUpdateRequest,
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
) -> StandardResponse[CandidateAttendanceItem]:
    res = await RoundService.update_candidate_attendance(
        db=db,
        drive_id=drive_id,
        round_id=round_id,
        application_id=application_id,
        institution_id=tenant.id,
        user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Candidate attendance marked as {payload.attendance_status}",
    )


@router.post(
    "/drives/{drive_id}/rounds/{round_id}/attendance/bulk",
    response_model=StandardResponse[dict],
    summary="Bulk mark candidate attendance for a round",
)
async def bulk_update_attendance(
    drive_id: int,
    round_id: int,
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
    count = await RoundService.bulk_update_attendance(
        db=db,
        drive_id=drive_id,
        round_id=round_id,
        institution_id=tenant.id,
        user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data={"updated_count": count, "attendance_status": payload.attendance_status},
        message=f"Successfully marked {count} candidates as {payload.attendance_status}",
    )