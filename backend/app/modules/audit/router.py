from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.audit.schemas import AuditLogListResponse, AuditLogResponse
from app.modules.audit.service import get_audit_log_by_id, list_audit_logs
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/audit-logs", tags=["Audit Trail"])


@router.get("", response_model=StandardResponse[AuditLogListResponse])
async def get_audit_logs(
    request: Request,
    action: Optional[str] = Query(None, description="Filter by event action name"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    resource_id: Optional[str] = Query(None, description="Filter by resource identifier"),
    actor_user_id: Optional[int] = Query(None, description="Filter by actor user ID"),
    institution_id: Optional[int] = Query(None, description="Filter by institution (Super Admin only)"),
    start_date: Optional[datetime] = Query(None, description="Filter records on or after UTC datetime"),
    end_date: Optional[datetime] = Query(None, description="Filter records on or before UTC datetime"),
    limit: int = Query(50, ge=1, le=200, description="Page limit"),
    offset: int = Query(0, ge=0, description="Page offset"),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[AuditLogListResponse]:
    items, total = await list_audit_logs(
        db,
        current_user,
        institution_id=institution_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        actor_user_id=actor_user_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return StandardResponse(
        data=AuditLogListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        ),
        message="Audit logs retrieved successfully.",
    )


@router.get("/{id}", response_model=StandardResponse[AuditLogResponse])
async def get_audit_log_entry(
    id: int,
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[AuditLogResponse]:
    log = await get_audit_log_by_id(db, id, current_user)
    return StandardResponse(
        data=log,
        message="Audit log entry retrieved successfully.",
    )