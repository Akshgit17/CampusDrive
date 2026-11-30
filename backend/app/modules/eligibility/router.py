from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.eligibility.schemas import (
    EligibilityOverrideCreate,
    EligibilityOverrideResponse,
    EligibilityRuleCreate,
    EligibilityRuleResponse,
    EligibilityRuleVersionResponse,
    EligibilitySimulationRequest,
    EligibilitySimulationResponse,
    StudentEligibilityResponse,
)
from app.modules.eligibility.service import EligibilityService
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.students.service import StudentService
from app.shared.serializers import StandardResponse

router = APIRouter(tags=["Configurable Eligibility Engine"])


@router.post(
    "/drives/{drive_id}/rules",
    response_model=StandardResponse[EligibilityRuleVersionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Save declarative AST rule for placement drive (creates immutable version)",
)
async def save_drive_eligibility_rule(
    drive_id: int,
    payload: EligibilityRuleCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[EligibilityRuleVersionResponse]:
    service = EligibilityService(db)
    version = await service.save_rule(
        drive_id=drive_id,
        institution_id=tenant.id,
        user_id=current_user.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=EligibilityRuleVersionResponse.model_validate(version),
        message=f"Eligibility rule version {version.version_number} saved and activated.",
    )


@router.get(
    "/drives/{drive_id}/rules",
    response_model=StandardResponse[EligibilityRuleResponse],
    summary="Get active eligibility rule AST and version metadata",
)
async def get_drive_eligibility_rule(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[EligibilityRuleResponse]:
    service = EligibilityService(db)
    rule, version = await service.get_active_rule(drive_id, tenant.id)
    if not rule or not version:
        raise NotFoundException("No eligibility rules configured for this placement drive.")

    return StandardResponse(
        success=True,
        data=EligibilityRuleResponse(
            id=rule.id,
            drive_id=rule.drive_id,
            name=rule.name,
            active_version_number=rule.active_version_number,
            active_rule_ast=version.rule_ast,
            total_versions=len(rule.versions),
            created_at=rule.created_at,
        ),
    )


@router.post(
    "/drives/{drive_id}/simulate",
    response_model=StandardResponse[EligibilitySimulationResponse],
    summary="Simulate eligible candidate counts and department distribution (TPO Pre-Flight)",
)
async def simulate_drive_eligibility(
    drive_id: int,
    payload: EligibilitySimulationRequest,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.COMPANY_ADMIN,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[EligibilitySimulationResponse]:
    service = EligibilityService(db)
    simulation = await service.simulate_drive_eligibility(
        drive_id=drive_id,
        institution_id=tenant.id,
        custom_ast=payload.rule_ast,
    )
    return StandardResponse(
        success=True,
        data=simulation,
        message=f"Simulation complete: {simulation.total_eligible} of {simulation.total_candidates_evaluated} candidates eligible ({simulation.overall_eligibility_rate_percent}%).",
    )


@router.get(
    "/drives/{drive_id}/my-eligibility",
    response_model=StandardResponse[StudentEligibilityResponse],
    summary="Student gets explainable pass/fail eligibility breakdown for drive",
)
async def get_my_drive_eligibility(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentEligibilityResponse]:
    student_service = StudentService(db)
    student = await student_service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")

    service = EligibilityService(db)
    result = await service.evaluate_student(
        drive_id=drive_id,
        student_id=student.id,
        institution_id=tenant.id,
    )
    return StandardResponse(
        success=True,
        data=result,
        message="Eligible to apply for this drive." if result.is_eligible else "Ineligible for this drive based on active criteria.",
    )


@router.get(
    "/drives/{drive_id}/students/{student_id}/eligibility",
    response_model=StandardResponse[StudentEligibilityResponse],
    summary="Evaluate and view explainable eligibility breakdown for a specific student",
)
async def get_student_drive_eligibility(
    drive_id: int,
    student_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentEligibilityResponse]:
    service = EligibilityService(db)
    result = await service.evaluate_student(
        drive_id=drive_id,
        student_id=student_id,
        institution_id=tenant.id,
    )
    return StandardResponse(
        success=True,
        data=result,
    )


@router.post(
    "/drives/{drive_id}/overrides",
    response_model=StandardResponse[EligibilityOverrideResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Grant manual eligibility override with formal justification (TPO)",
)
async def grant_eligibility_override(
    drive_id: int,
    payload: EligibilityOverrideCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[EligibilityOverrideResponse]:
    service = EligibilityService(db)
    override = await service.grant_override(
        drive_id=drive_id,
        institution_id=tenant.id,
        granted_by_user_id=current_user.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=EligibilityOverrideResponse.model_validate(override),
        message=f"Manual eligibility override granted for student {payload.student_id}.",
    )