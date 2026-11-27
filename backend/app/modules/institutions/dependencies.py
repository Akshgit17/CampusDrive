from typing import Optional
from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.institutions.models import Institution
from app.modules.institutions.service import InstitutionService


async def get_current_tenant(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    x_tenant_id: Optional[int] = Header(None, alias="X-Tenant-ID"),
    x_tenant_subdomain: Optional[str] = Header(None, alias="X-Tenant-Subdomain"),
) -> Institution:
    # Resolves and validates the active tenant for the request context.
    service = InstitutionService(db)
    tenant: Optional[Institution] = None

    effective_tenant_id = x_tenant_id
    if effective_tenant_id is None and request.query_params.get("tenant_id"):
        try:
            effective_tenant_id = int(request.query_params.get("tenant_id"))
        except (ValueError, TypeError):
            pass

    if current_user.role == UserRole.SUPER_ADMIN.value:
        # Super admin can operate across tenants by explicit header or fallback to assigned tenant
        if effective_tenant_id is not None:
            tenant = await service.get_institution_by_id(effective_tenant_id)
        elif x_tenant_subdomain:
            tenant = await service.get_institution_by_subdomain(x_tenant_subdomain)
        elif current_user.institution_id is not None:
            tenant = await service.get_institution_by_id(current_user.institution_id)
        else:
            institutions = await service.list_all_institutions()
            if institutions:
                # Prioritize institution with active placement drives so Super Admin sees configured data
                from sqlalchemy import select as sa_select
                from app.modules.drives.models import PlacementDrive
                drive_inst_res = await db.execute(
                    sa_select(PlacementDrive.institution_id).limit(1)
                )
                active_inst_id = drive_inst_res.scalar_one_or_none()
                if active_inst_id:
                    matched = next((i for i in institutions if i.id == active_inst_id), None)
                    tenant = matched or institutions[0]
                else:
                    tenant = institutions[0]

        if not tenant:
            raise NotFoundException("Target institution tenant not found or not specified.", code="TENANT_NOT_FOUND")
        return tenant

    # For all tenant-scoped roles, user must be bound to an institution
    if current_user.institution_id is None:
        raise ForbiddenException("User account is not associated with an institution.", code="NO_TENANT_ASSOCIATION")

    tenant = await service.get_institution_by_id(current_user.institution_id)
    if not tenant:
        raise NotFoundException("Assigned institution tenant does not exist.", code="TENANT_NOT_FOUND")

    # Guard: Suspended institutions are completely locked down for non-super-admins
    if tenant.status == "SUSPENDED":
        raise ForbiddenException(
            "This institution has been suspended. Please contact platform administration.",
            code="TENANT_SUSPENDED",
        )

    return tenant


async def require_active_tenant(
    tenant: Institution = Depends(get_current_tenant),
) -> Institution:
    # Verifies the resolved tenant is fully active
    if tenant.status != "ACTIVE":
        raise ForbiddenException(
            f"Institution is not active (current status: {tenant.status}).",
            code="TENANT_INACTIVE",
        )
    return tenant