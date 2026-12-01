from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.applications.schemas import (
    ApplicationResponse,
    ApplicationStageTransitionRequest,
    ApplicationSubmitRequest,
    ApplicationSwitchResumeRequest,
    ApplicationWithdrawRequest,
    BulkStageTransitionRequest,
    DrivePipelineResponse,
)
from app.modules.applications.service import ApplicationService
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.shared.serializers import StandardResponse

router = APIRouter(tags=["Application Management & Candidate Pipeline"])


@router.post(
    "/applications",
    response_model=StandardResponse[ApplicationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Submit student application for a placement drive (validates eligibility AST and policy)",
)
async def submit_application(
    payload: ApplicationSubmitRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ApplicationResponse]:
    if not payload.drive_id:
        raise BadRequestException("drive_id is required")
    application = await ApplicationService.submit_application(
        db=db,
        student_user_id=current_user.id,
        institution_id=tenant.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=application,
        message="Application submitted successfully",
    )


@router.get(
    "/applications/my",
    response_model=StandardResponse[List[ApplicationResponse]],
    summary="List all applications submitted by logged-in student candidate",
)
@router.get(
    "/applications/my-applications",
    response_model=StandardResponse[List[ApplicationResponse]],
    summary="List all applications submitted by logged-in student candidate (alias)",
)
async def get_my_applications(
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[ApplicationResponse]]:
    apps = await ApplicationService.get_my_applications(db, current_user.id)
    return StandardResponse(
        success=True,
        data=apps,
    )


@router.get(
    "/applications/{application_id}",
    response_model=StandardResponse[ApplicationResponse],
    summary="Get single application details, candidate info, and stage history",
)
async def get_application_details(
    application_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ApplicationResponse]:
    app_res = await ApplicationService.get_application_by_id(db, application_id)
    # If caller is student, verify ownership
    if current_user.role == UserRole.STUDENT:
        if app_res.student_id != current_user.id:
            # Check student profile user_id
            stud_app = await ApplicationService.get_my_applications(db, current_user.id)
            if not any(a.id == application_id for a in stud_app):
                raise ForbiddenException("You are not authorized to view this application")

    return StandardResponse(
        success=True,
        data=app_res,
    )


@router.post(
    "/applications/{application_id}/withdraw",
    response_model=StandardResponse[ApplicationResponse],
    summary="Withdraw candidate application before registration closure",
)
async def withdraw_application(
    application_id: int,
    payload: ApplicationWithdrawRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ApplicationResponse]:
    updated_app = await ApplicationService.withdraw_application(
        db=db,
        student_user_id=current_user.id,
        application_id=application_id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=updated_app,
        message="Application withdrawn successfully",
    )


@router.post(
    "/applications/{application_id}/switch-resume",
    response_model=StandardResponse[ApplicationResponse],
    summary="Switch submitted resume before registration deadline",
)
async def switch_application_resume(
    application_id: int,
    payload: ApplicationSwitchResumeRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ApplicationResponse]:
    updated_app = await ApplicationService.switch_application_resume(
        db=db,
        student_user_id=current_user.id,
        application_id=application_id,
        new_resume_document_id=payload.resume_document_id,
    )
    return StandardResponse(
        success=True,
        data=updated_app,
        message="Resume updated successfully",
    )


@router.put(
    "/applications/{application_id}/stage",
    response_model=StandardResponse[ApplicationResponse],
    summary="Advance or change application stage in recruitment pipeline",
)
async def transition_application_stage(
    application_id: int,
    payload: ApplicationStageTransitionRequest,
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
) -> StandardResponse[ApplicationResponse]:
    updated_app = await ApplicationService.transition_stage(
        db=db,
        user=current_user,
        application_id=application_id,
        institution_id=tenant.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=updated_app,
        message=f"Application stage updated to {payload.to_stage}",
    )


@router.get(
    "/drives/{drive_id}/pipeline",
    response_model=StandardResponse[DrivePipelineResponse],
    summary="Recruitment pipeline Kanban/table view for a drive",
)
async def get_drive_pipeline(
    drive_id: int,
    request: Request,
    stage: Optional[str] = Query(None),
    position_id: Optional[int] = Query(None),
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
) -> StandardResponse[DrivePipelineResponse]:
    ip = request.client.host if request.client else None
    pipeline = await ApplicationService.get_drive_pipeline(
        db=db,
        user=current_user,
        drive_id=drive_id,
        institution_id=tenant.id,
        stage_filter=stage,
        position_id=position_id,
        ip_address=ip,
    )
    return StandardResponse(
        success=True,
        data=pipeline,
    )


@router.post(
    "/drives/{drive_id}/pipeline/bulk-stage-transition",
    response_model=StandardResponse[dict],
    summary="Bulk update candidates to a new recruitment stage (e.g. shortlisting 50 students)",
)
async def bulk_stage_transition(
    drive_id: int,
    payload: BulkStageTransitionRequest,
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
    updated_count = await ApplicationService.bulk_transition_stages(
        db=db,
        user=current_user,
        drive_id=drive_id,
        institution_id=tenant.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data={"updated_count": updated_count, "to_stage": payload.to_stage},
        message=f"Successfully transitioned {updated_count} applications to {payload.to_stage}",
    )