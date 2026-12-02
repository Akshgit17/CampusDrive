from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.notifications.schemas import (
    AnnouncementCreate,
    AnnouncementResponse,
    AnnouncementUpdate,
    NotificationListResponse,
    NotificationResponse,
)
from app.modules.notifications.service import (
    create_announcement,
    delete_announcement,
    get_announcement,
    list_announcements,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    update_announcement,
)
from app.shared.serializers import StandardResponse

router = APIRouter(tags=["Notification Center & Announcements"])


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
@router.get(
    "/notifications",
    response_model=StandardResponse[NotificationListResponse],
    summary="Get authenticated user's notifications and unread tally",
)
async def list_notifications_endpoint(
    is_read: Optional[bool] = Query(None, description="Filter by read status"),
    category: Optional[str] = Query(None, description="Filter by notification category"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[NotificationListResponse]:
    res = await list_user_notifications(
        db=db,
        user_id=current_user.id,
        is_read=is_read,
        category=category,
    )
    return StandardResponse(success=True, data=res)


@router.put(
    "/notifications/{notification_id}/read",
    response_model=StandardResponse[NotificationResponse],
    summary="Mark single notification as read",
)
async def mark_notification_read_endpoint(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[NotificationResponse]:
    res = await mark_notification_read(
        db=db,
        user_id=current_user.id,
        notification_id=notification_id,
    )
    return StandardResponse(success=True, data=res, message="Notification marked as read")


@router.put(
    "/notifications/read-all",
    response_model=StandardResponse[dict],
    summary="Mark all unread notifications as read for current user",
)
async def mark_all_notifications_read_endpoint(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[dict]:
    count = await mark_all_notifications_read(db=db, user_id=current_user.id)
    return StandardResponse(
        success=True,
        data={"marked_read_count": count},
        message=f"Marked {count} notification(s) as read",
    )


# ---------------------------------------------------------------------------
# Announcements
# ---------------------------------------------------------------------------
@router.post(
    "/announcements",
    response_model=StandardResponse[AnnouncementResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Publish official TPO announcement with batch/department scoping",
)
async def create_announcement_endpoint(
    payload: AnnouncementCreate,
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
) -> StandardResponse[AnnouncementResponse]:
    res = await create_announcement(
        db=db,
        institution_id=tenant.id,
        ann_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Announcement '{res.title}' published successfully",
    )


@router.get(
    "/announcements",
    response_model=StandardResponse[List[AnnouncementResponse]],
    summary="List official announcements scoped to current user",
)
async def list_announcements_endpoint(
    category: Optional[str] = Query(None, description="Filter by category"),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[AnnouncementResponse]]:
    res = await list_announcements(
        db=db,
        institution_id=tenant.id,
        current_user=current_user,
        category=category,
    )
    return StandardResponse(success=True, data=res)


@router.get(
    "/announcements/{announcement_id}",
    response_model=StandardResponse[AnnouncementResponse],
    summary="Get single announcement details",
)
async def get_announcement_endpoint(
    announcement_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[AnnouncementResponse]:
    res = await get_announcement(
        db=db,
        institution_id=tenant.id,
        announcement_id=announcement_id,
        current_user=current_user,
    )
    return StandardResponse(success=True, data=res)


@router.put(
    "/announcements/{announcement_id}",
    response_model=StandardResponse[AnnouncementResponse],
    summary="Update announcement content or pin status",
)
async def update_announcement_endpoint(
    announcement_id: int,
    payload: AnnouncementUpdate,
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
) -> StandardResponse[AnnouncementResponse]:
    res = await update_announcement(
        db=db,
        institution_id=tenant.id,
        announcement_id=announcement_id,
        update_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Announcement '{res.title}' updated successfully",
    )


@router.delete(
    "/announcements/{announcement_id}",
    response_model=StandardResponse[dict],
    summary="Delete announcement",
)
async def delete_announcement_endpoint(
    announcement_id: int,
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
) -> StandardResponse[dict]:
    await delete_announcement(
        db=db,
        institution_id=tenant.id,
        announcement_id=announcement_id,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data={"deleted_announcement_id": announcement_id},
        message="Announcement deleted successfully",
    )