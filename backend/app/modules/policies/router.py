import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.core.storage import get_storage_provider
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.policies.models import PlacementPolicy, PolicyTierBand, StudentPlacementStatus
from app.modules.policies.schemas import (
    PlacementPolicyCreate,
    PlacementPolicyResponse,
    PolicyComplianceCheckRequest,
    PolicyComplianceResult,
    PolicyImpactSimulationResponse,
    PolicyOverrideCreate,
    PolicyOverrideResponse,
    PolicyTierBandResponse,
    StudentPlacementStatusResponse,
    StudentPlacementStatusUpdate,
)
from app.modules.policies.service import PolicyService
from app.modules.students.service import StudentService
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/policies", tags=["Institutional Placement Policy Engine"])


def _format_policy_response(policy: PlacementPolicy) -> PlacementPolicyResponse:
    bands = [
        PolicyTierBandResponse(
            id=b.id,
            policy_id=b.policy_id,
            tier_name=b.tier_name,
            min_ctc=float(b.min_ctc),
            max_ctc=float(b.max_ctc) if b.max_ctc is not None else None,
            order_rank=b.order_rank,
            max_offers_in_tier=b.max_offers_in_tier,
        )
        for b in sorted(policy.tier_bands, key=lambda x: x.order_rank)
    ]
    return PlacementPolicyResponse(
        id=policy.id,
        institution_id=policy.institution_id,
        name=policy.name,
        description=policy.description,
        policy_document_path=policy.policy_document_path,
        policy_document_name=policy.policy_document_name,
        is_active=policy.is_active,
        one_offer_rule=policy.one_offer_rule,
        max_offers_allowed=policy.max_offers_allowed,
        max_active_applications=policy.max_active_applications,
        allow_dream_upgrade=policy.allow_dream_upgrade,
        dream_upgrade_multiplier=float(policy.dream_upgrade_multiplier) if policy.dream_upgrade_multiplier else None,
        enforce_debarment=policy.enforce_debarment,
        tier_bands=bands,
        created_at=policy.created_at,
        updated_at=policy.updated_at,
    )


def _format_status_response(status_record: StudentPlacementStatus, policy: PlacementPolicy) -> StudentPlacementStatusResponse:
    now = datetime.now(timezone.utc)
    is_debarred = False
    if status_record.current_status == "DEBARRED":
        is_debarred = True
    elif status_record.debarred_until:
        d_until = status_record.debarred_until
        if d_until.tzinfo is None:
            d_until = d_until.replace(tzinfo=timezone.utc)
        if d_until > now:
            is_debarred = True

    tier_name = None
    for b in policy.tier_bands:
        if b.order_rank == status_record.current_tier_rank:
            tier_name = b.tier_name
            break

    return StudentPlacementStatusResponse(
        id=status_record.id,
        student_id=status_record.student_id,
        institution_id=status_record.institution_id,
        current_status=status_record.current_status,
        accepted_offer_id=status_record.accepted_offer_id,
        current_highest_ctc=float(status_record.current_highest_ctc),
        current_tier_rank=status_record.current_tier_rank,
        current_tier_name=tier_name,
        active_applications_count=status_record.active_applications_count,
        total_offers_count=status_record.total_offers_count,
        debarred_until=status_record.debarred_until,
        debarment_reason=status_record.debarment_reason,
        is_debarred=is_debarred,
    )


@router.get(
    "/active",
    response_model=StandardResponse[PlacementPolicyResponse],
    summary="Get active placement policy and tier bands for the institution",
)
async def get_active_policy(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementPolicyResponse]:
    policy = await PolicyService.get_active_policy(db, tenant.id)
    return StandardResponse(
        success=True,
        data=_format_policy_response(policy),
    )


@router.post(
    "/active",
    response_model=StandardResponse[PlacementPolicyResponse],
    summary="Configure institutional placement policy and custom CTC tier bands",
)
async def configure_active_policy(
    payload: PlacementPolicyCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementPolicyResponse]:
    policy = await PolicyService.create_or_update_policy(db, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=_format_policy_response(policy),
        message="Institutional placement policy updated successfully",
    )


@router.post(
    "/active/document",
    response_model=StandardResponse[PlacementPolicyResponse],
    summary="Upload official institutional placement policy document (PDF/Word)",
)
async def upload_policy_document(
    file: UploadFile = File(...),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementPolicyResponse]:
    policy = await PolicyService.get_active_policy(db, tenant.id)
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise BadRequestException("Policy document file size must be less than 10MB")

    updated = await PolicyService.save_policy_document(
        db=db,
        institution_id=tenant.id,
        policy_id=policy.id,
        file_bytes=content,
        filename=file.filename or "policy_document.pdf",
    )
    return StandardResponse(
        success=True,
        data=_format_policy_response(updated),
        message="Policy document uploaded successfully",
    )


@router.get(
    "/active/document",
    summary="Download or stream official institutional placement policy document",
)
async def download_policy_document(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    policy = await PolicyService.get_active_policy(db, tenant.id)
    if not policy.policy_document_path:
        raise NotFoundException("No policy document has been uploaded for this institution")

    filename = policy.policy_document_name or "placement_policy.pdf"
    if os.path.exists(policy.policy_document_path):
        return FileResponse(
            path=policy.policy_document_path,
            filename=filename,
            media_type="application/octet-stream",
        )

    storage = get_storage_provider()
    try:
        file_bytes = await storage.get_file_bytes(policy.policy_document_path)
    except BadRequestException:
        raise NotFoundException("No policy document has been uploaded for this institution")

    return Response(
        content=file_bytes,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/my-status",
    response_model=StandardResponse[StudentPlacementStatusResponse],
    summary="Get current user student placement status and tier rank",
)
async def get_my_placement_status(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentPlacementStatusResponse]:
    student_svc = StudentService(db)
    student = await student_svc.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found")

    policy = await PolicyService.get_active_policy(db, tenant.id)
    status_rec = await PolicyService.get_or_create_student_status(db, student.id, tenant.id)
    return StandardResponse(
        success=True,
        data=_format_status_response(status_rec, policy),
    )


@router.get(
    "/students/{student_id}/status",
    response_model=StandardResponse[StudentPlacementStatusResponse],
    summary="Get candidate placement status and debarment/tier state",
)
async def get_student_status(
    student_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentPlacementStatusResponse]:
    policy = await PolicyService.get_active_policy(db, tenant.id)
    status_rec = await PolicyService.get_or_create_student_status(db, student_id, tenant.id)
    return StandardResponse(
        success=True,
        data=_format_status_response(status_rec, policy),
    )


@router.put(
    "/students/{student_id}/status",
    response_model=StandardResponse[StudentPlacementStatusResponse],
    summary="Update candidate placement status (e.g. mark debarred, update tier/CTC)",
)
async def update_student_status(
    student_id: int,
    payload: StudentPlacementStatusUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentPlacementStatusResponse]:
    policy = await PolicyService.get_active_policy(db, tenant.id)
    updated = await PolicyService.update_student_status(db, student_id, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=_format_status_response(updated, policy),
        message="Student placement status updated successfully",
    )


@router.post(
    "/check-compliance",
    response_model=StandardResponse[PolicyComplianceResult],
    summary="Evaluate if a student complies with institutional placement policy for a drive",
)
async def check_compliance(
    payload: PolicyComplianceCheckRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PolicyComplianceResult]:
    student_id = payload.student_id
    if student_id is None:
        if current_user.role != UserRole.STUDENT:
            raise BadRequestException("student_id is required for staff callers")
        student_svc = StudentService(db)
        student = await student_svc.get_student_by_user_id(current_user.id)
        if not student:
            raise NotFoundException("Student profile not found")
        student_id = student.id

    result = await PolicyService.check_policy_compliance(
        db=db,
        student_id=student_id,
        drive_id=payload.drive_id,
        institution_id=tenant.id,
    )
    return StandardResponse(
        success=True,
        data=result,
    )


@router.get(
    "/drives/{drive_id}/simulate-impact",
    response_model=StandardResponse[PolicyImpactSimulationResponse],
    summary="Pre-Application Student Policy Impact Simulator (explains tier locks and quota impact)",
)
async def simulate_drive_policy_impact(
    drive_id: int,
    student_id: Optional[int] = Query(None),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PolicyImpactSimulationResponse]:
    target_student_id = student_id
    if target_student_id is None:
        if current_user.role != UserRole.STUDENT:
            raise BadRequestException("student_id query parameter is required for non-student users")
        student_svc = StudentService(db)
        student = await student_svc.get_student_by_user_id(current_user.id)
        if not student:
            raise NotFoundException("Student profile not found")
        target_student_id = student.id

    sim = await PolicyService.simulate_student_policy_impact(
        db=db,
        student_id=target_student_id,
        drive_id=drive_id,
        institution_id=tenant.id,
    )
    return StandardResponse(
        success=True,
        data=sim,
    )


@router.post(
    "/overrides",
    response_model=StandardResponse[PolicyOverrideResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Grant an institutional policy override to a candidate",
)
async def grant_policy_override(
    payload: PolicyOverrideCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PolicyOverrideResponse]:
    override = await PolicyService.grant_policy_override(
        db=db,
        institution_id=tenant.id,
        authorized_by_user_id=current_user.id,
        data=payload,
    )
    return StandardResponse(
        success=True,
        data=PolicyOverrideResponse.model_validate(override),
        message="Institutional policy override granted successfully",
    )