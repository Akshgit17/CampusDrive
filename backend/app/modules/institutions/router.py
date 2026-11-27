from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import get_current_tenant, require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.institutions.schemas import (
    AcademicBatchCreate,
    AcademicBatchResponse,
    CoordinatorAssignmentRequest,
    DegreeProgramCreate,
    DegreeProgramResponse,
    DepartmentCreate,
    DepartmentResponse,
    InstitutionAdminCreate,
    InstitutionAdminResponse,
    InstitutionCreate,
    InstitutionPublicItem,
    InstitutionResponse,
    InstitutionSettingsResponse,
    InstitutionSettingsUpdate,
    InstitutionUpdate,
)
from app.modules.institutions.service import InstitutionService
from app.shared.serializers import StandardResponse

router = APIRouter(tags=["Institutions & Multi-Tenancy"])


async def _enrich_institution_response(inst: Institution, service: InstitutionService) -> InstitutionResponse:
    resp = InstitutionResponse.model_validate(inst)
    tpo = await service.get_institution_primary_tpo(inst.id)
    if tpo:
        resp.primary_tpo_name = tpo.full_name
        resp.primary_tpo_email = tpo.email
    return resp


@router.get(
    "/institutions/public",
    response_model=StandardResponse[List[InstitutionPublicItem]],
    summary="List active institutions for registration (Public)",
)
async def list_public_institutions(
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[InstitutionPublicItem]]:
    service = InstitutionService(db)
    institutions = await service.list_all_institutions()
    active_insts = [i for i in institutions if i.status == "ACTIVE"]
    return StandardResponse(
        success=True,
        data=[InstitutionPublicItem.model_validate(i) for i in active_insts],
    )


@router.get(
    "/institutions",
    response_model=StandardResponse[List[InstitutionResponse]],
    summary="List all institutions (Super Admin)",
)
async def list_institutions(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[List[InstitutionResponse]]:
    service = InstitutionService(db)
    institutions = await service.list_all_institutions()
    data = [await _enrich_institution_response(inst, service) for inst in institutions]
    return StandardResponse(
        success=True,
        data=data,
    )


@router.post(
    "/institutions",
    response_model=StandardResponse[InstitutionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Onboard new institution (Super Admin)",
)
async def create_institution(
    payload: InstitutionCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[InstitutionResponse]:
    service = InstitutionService(db)
    institution = await service.create_institution(payload)
    resp = await _enrich_institution_response(institution, service)
    return StandardResponse(
        success=True,
        data=resp,
        message="Institution tenant onboarded successfully.",
    )


@router.get(
    "/institutions/by-subdomain/{subdomain}",
    response_model=StandardResponse[InstitutionResponse],
    summary="Resolve institution branding by subdomain (Public)",
)
async def get_institution_by_subdomain(
    subdomain: str,
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[InstitutionResponse]:
    service = InstitutionService(db)
    institution = await service.get_institution_by_subdomain(subdomain)
    if not institution:
        raise NotFoundException(f"Institution with subdomain '{subdomain}' not found.", code="TENANT_NOT_FOUND")
    return StandardResponse(
        success=True,
        data=InstitutionResponse.model_validate(institution),
    )


@router.get(
    "/institutions/current",
    response_model=StandardResponse[InstitutionResponse],
    summary="Get current tenant details",
)
async def get_current_institution(
    tenant: Institution = Depends(get_current_tenant),
) -> StandardResponse[InstitutionResponse]:
    return StandardResponse(
        success=True,
        data=InstitutionResponse.model_validate(tenant),
    )


@router.put(
    "/institutions/current",
    response_model=StandardResponse[InstitutionResponse],
    summary="Update current tenant configuration",
)
async def update_current_institution(
    payload: InstitutionUpdate,
    tenant: Institution = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)),
) -> StandardResponse[InstitutionResponse]:
    service = InstitutionService(db)
    updated = await service.update_institution(tenant.id, payload)
    return StandardResponse(
        success=True,
        data=InstitutionResponse.model_validate(updated),
        message="Institution details updated successfully.",
    )


@router.get(
    "/institutions/settings",
    response_model=StandardResponse[InstitutionSettingsResponse],
    summary="Get tenant placement policies and operational settings",
)
async def get_institution_settings(
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
) -> StandardResponse[InstitutionSettingsResponse]:
    service = InstitutionService(db)
    settings = await service.get_settings(tenant.id)
    return StandardResponse(
        success=True,
        data=InstitutionSettingsResponse.model_validate(settings),
    )


@router.put(
    "/institutions/settings",
    response_model=StandardResponse[InstitutionSettingsResponse],
    summary="Update tenant placement policies and operational settings",
)
async def update_institution_settings(
    payload: InstitutionSettingsUpdate,
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)),
) -> StandardResponse[InstitutionSettingsResponse]:
    service = InstitutionService(db)
    updated = await service.update_settings(tenant.id, payload)
    return StandardResponse(
        success=True,
        data=InstitutionSettingsResponse.model_validate(updated),
        message="Institution settings updated successfully.",
    )


@router.get(
    "/institutions/{institution_id}",
    response_model=StandardResponse[InstitutionResponse],
    summary="Get institution details by ID (Super Admin)",
)
async def get_institution_by_id(
    institution_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[InstitutionResponse]:
    service = InstitutionService(db)
    institution = await service.get_institution_by_id(institution_id)
    if not institution:
        raise NotFoundException(f"Institution with ID {institution_id} not found.", code="TENANT_NOT_FOUND")
    return StandardResponse(
        success=True,
        data=InstitutionResponse.model_validate(institution),
    )


@router.put(
    "/institutions/{institution_id}",
    response_model=StandardResponse[InstitutionResponse],
    summary="Update institution by ID (Super Admin)",
)
async def update_institution_by_id(
    institution_id: int,
    payload: InstitutionUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[InstitutionResponse]:
    service = InstitutionService(db)
    updated = await service.update_institution(institution_id, payload)
    return StandardResponse(
        success=True,
        data=InstitutionResponse.model_validate(updated),
        message="Institution details updated successfully.",
    )


@router.delete(
    "/institutions/{institution_id}",
    response_model=StandardResponse[dict],
    summary="Delete institution by ID (Super Admin)",
)
async def delete_institution_by_id(
    institution_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[dict]:
    service = InstitutionService(db)
    await service.delete_institution(institution_id)
    return StandardResponse(
        success=True,
        data={"institution_id": institution_id, "deleted": True},
        message="Institution deleted successfully.",
    )


@router.get(
    "/institutions/{institution_id}/admins",
    response_model=StandardResponse[List[InstitutionAdminResponse]],
    summary="List placement officers & admins for an institution",
)
async def list_institution_admins(
    institution_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[List[InstitutionAdminResponse]]:
    service = InstitutionService(db)
    admins = await service.list_institution_admins(institution_id)
    return StandardResponse(
        success=True,
        data=[InstitutionAdminResponse.model_validate(a) for a in admins],
    )


@router.post(
    "/institutions/{institution_id}/admins",
    response_model=StandardResponse[InstitutionAdminResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Provision placement officer / TPO admin for institution",
)
async def add_institution_admin(
    institution_id: int,
    payload: InstitutionAdminCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> StandardResponse[InstitutionAdminResponse]:
    service = InstitutionService(db)
    admin = await service.add_institution_admin(institution_id, payload)
    return StandardResponse(
        success=True,
        data=InstitutionAdminResponse.model_validate(admin),
        message=f"Placement Officer '{admin.full_name}' provisioned successfully.",
    )


@router.get(
    "/departments",
    response_model=StandardResponse[List[DepartmentResponse]],
    summary="List departments in current tenant",
)
async def list_departments(
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[List[DepartmentResponse]]:
    service = InstitutionService(db)
    departments = await service.list_departments(tenant.id)
    return StandardResponse(
        success=True,
        data=[DepartmentResponse.model_validate(d) for d in departments],
    )


@router.post(
    "/departments",
    response_model=StandardResponse[DepartmentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create department in current tenant",
)
async def create_department(
    payload: DepartmentCreate,
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)),
) -> StandardResponse[DepartmentResponse]:
    service = InstitutionService(db)
    department = await service.create_department(tenant.id, payload)
    return StandardResponse(
        success=True,
        data=DepartmentResponse.model_validate(department),
        message=f"Department '{department.name}' created.",
    )


@router.post(
    "/programs",
    response_model=StandardResponse[DegreeProgramResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create degree program under department in current tenant",
)
async def create_degree_program(
    payload: DegreeProgramCreate,
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)),
) -> StandardResponse[DegreeProgramResponse]:
    service = InstitutionService(db)
    program = await service.create_degree_program(tenant.id, payload)
    return StandardResponse(
        success=True,
        data=DegreeProgramResponse.model_validate(program),
        message=f"Degree program '{program.name}' created.",
    )


@router.get(
    "/batches",
    response_model=StandardResponse[List[AcademicBatchResponse]],
    summary="List academic batches in current tenant",
)
async def list_academic_batches(
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[List[AcademicBatchResponse]]:
    service = InstitutionService(db)
    batches = await service.list_batches(tenant.id)
    return StandardResponse(
        success=True,
        data=[AcademicBatchResponse.model_validate(b) for b in batches],
    )


@router.post(
    "/batches",
    response_model=StandardResponse[AcademicBatchResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create academic batch in current tenant",
)
async def create_academic_batch(
    payload: AcademicBatchCreate,
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
) -> StandardResponse[AcademicBatchResponse]:
    service = InstitutionService(db)
    batch = await service.create_academic_batch(tenant.id, payload)
    return StandardResponse(
        success=True,
        data=AcademicBatchResponse.model_validate(batch),
        message=f"Academic batch '{batch.batch_name}' created.",
    )


@router.post(
    "/coordinators/assign",
    response_model=StandardResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Assign faculty coordinator to department",
)
async def assign_faculty_coordinator(
    payload: CoordinatorAssignmentRequest,
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)),
) -> StandardResponse[dict]:
    service = InstitutionService(db)
    mapping = await service.assign_coordinator(tenant.id, payload)
    return StandardResponse(
        success=True,
        data={
            "id": mapping.id,
            "user_id": mapping.user_id,
            "department_id": mapping.department_id,
            "can_verify_academics": mapping.can_verify_academics,
        },
        message="Faculty coordinator assigned successfully.",
    )