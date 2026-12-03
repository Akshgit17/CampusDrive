from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.modules.auth.models import User
from app.modules.audit.models import AuditLog
from app.modules.audit.schemas import AuditLogResponse


async def record_audit_log(
    db: AsyncSession,
    *,
    institution_id: Optional[int] = None,
    actor_user_id: Optional[int] = None,
    actor_role: Optional[str] = None,
    action: str,
    resource_type: str,
    resource_id: str,
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
    reason: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditLog:
    # Appends an immutable audit entry into the system ledger.
    log = AuditLog(
        institution_id=institution_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        before_state=before_state,
        after_state=after_state,
        reason=reason,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(log)
    await db.flush()
    return log


async def list_audit_logs(
    db: AsyncSession,
    current_user: User,
    *,
    institution_id: Optional[int] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    actor_user_id: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AuditLogResponse], int]:
    # Query builder with tenant isolation and multi-factor filtering.
    query = select(AuditLog).options(selectinload(AuditLog.actor))
    count_query = select(func.count(AuditLog.id))

    # Tenant scoping: non-superadmins are strictly locked to their tenant
    if current_user.role != UserRole.SUPER_ADMIN.value:
        query = query.where(AuditLog.institution_id == current_user.institution_id)
        count_query = count_query.where(AuditLog.institution_id == current_user.institution_id)
    elif institution_id is not None:
        query = query.where(AuditLog.institution_id == institution_id)
        count_query = count_query.where(AuditLog.institution_id == institution_id)

    if action:
        query = query.where(AuditLog.action == action)
        count_query = count_query.where(AuditLog.action == action)

    if resource_type:
        query = query.where(AuditLog.resource_type == resource_type)
        count_query = count_query.where(AuditLog.resource_type == resource_type)

    if resource_id:
        query = query.where(AuditLog.resource_id == str(resource_id))
        count_query = count_query.where(AuditLog.resource_id == str(resource_id))

    if actor_user_id:
        query = query.where(AuditLog.actor_user_id == actor_user_id)
        count_query = count_query.where(AuditLog.actor_user_id == actor_user_id)

    if start_date:
        query = query.where(AuditLog.created_at >= start_date)
        count_query = count_query.where(AuditLog.created_at >= start_date)

    if end_date:
        query = query.where(AuditLog.created_at <= end_date)
        count_query = count_query.where(AuditLog.created_at <= end_date)

    total_res = await db.execute(count_query)
    total = total_res.scalar() or 0

    query = query.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
    res = await db.execute(query)
    logs = res.scalars().all()

    items: List[AuditLogResponse] = []
    for log in logs:
        actor_name = log.actor.full_name if log.actor else None
        actor_email = log.actor.email if log.actor else None
        items.append(
            AuditLogResponse(
                id=log.id,
                institution_id=log.institution_id,
                actor_user_id=log.actor_user_id,
                actor_role=log.actor_role,
                actor_name=actor_name,
                actor_email=actor_email,
                action=log.action,
                resource_type=log.resource_type,
                resource_id=log.resource_id,
                before_state=log.before_state,
                after_state=log.after_state,
                reason=log.reason,
                ip_address=log.ip_address,
                user_agent=log.user_agent,
                created_at=log.created_at,
            )
        )

    return items, total


async def get_audit_log_by_id(
    db: AsyncSession,
    log_id: int,
    current_user: User,
) -> AuditLogResponse:
    query = (
        select(AuditLog)
        .options(selectinload(AuditLog.actor))
        .where(AuditLog.id == log_id)
    )
    res = await db.execute(query)
    log = res.scalar_one_or_none()
    if not log:
        raise NotFoundException("Audit log entry not found.")

    if (
        current_user.role != UserRole.SUPER_ADMIN.value
        and log.institution_id != current_user.institution_id
    ):
        raise ForbiddenException("Access denied to cross-institution audit record.")

    actor_name = log.actor.full_name if log.actor else None
    actor_email = log.actor.email if log.actor else None
    return AuditLogResponse(
        id=log.id,
        institution_id=log.institution_id,
        actor_user_id=log.actor_user_id,
        actor_role=log.actor_role,
        actor_name=actor_name,
        actor_email=actor_email,
        action=log.action,
        resource_type=log.resource_type,
        resource_id=log.resource_id,
        before_state=log.before_state,
        after_state=log.after_state,
        reason=log.reason,
        ip_address=log.ip_address,
        user_agent=log.user_agent,
        created_at=log.created_at,
    )