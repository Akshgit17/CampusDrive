from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.core.permissions import UserRole
from app.modules.auth.models import User
from app.modules.institutions.models import AcademicBatch, Department
from app.modules.notifications.models import (
    Announcement,
    AnnouncementTarget,
    Notification,
    NotificationDelivery,
)
from app.modules.notifications.schemas import (
    AnnouncementCreate,
    AnnouncementResponse,
    AnnouncementTargetResponse,
    AnnouncementUpdate,
    NotificationListResponse,
    NotificationResponse,
)
from app.modules.students.models import StudentProfile


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
async def create_notification(
    db: AsyncSession,
    user_id: int,
    title: str,
    message: str,
    category: str,
    action_url: Optional[str] = None,
    institution_id: Optional[int] = None,
) -> NotificationResponse:
    notif = Notification(
        institution_id=institution_id,
        user_id=user_id,
        title=title.strip(),
        message=message.strip(),
        category=category,
        action_url=action_url,
        is_read=False,
    )
    db.add(notif)
    await db.flush()

    delivery = NotificationDelivery(
        notification_id=notif.id,
        channel="IN_APP",
        status="DELIVERED",
        delivered_at=datetime.now(timezone.utc),
    )
    db.add(delivery)
    await db.commit()
    await db.refresh(notif)

    return NotificationResponse.model_validate(notif)


async def list_user_notifications(
    db: AsyncSession,
    user_id: int,
    is_read: Optional[bool] = None,
    category: Optional[str] = None,
) -> NotificationListResponse:
    query = select(Notification).where(Notification.user_id == user_id)
    if is_read is not None:
        query = query.where(Notification.is_read == is_read)
    if category is not None:
        query = query.where(Notification.category == category)

    query = query.order_by(Notification.created_at.desc())
    notifications = (await db.scalars(query)).all()

    unread_count = await db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read == False,
        )
    )

    items = [NotificationResponse.model_validate(n) for n in notifications]
    return NotificationListResponse(
        notifications=items,
        unread_count=unread_count or 0,
        total_count=len(items),
    )


async def mark_notification_read(
    db: AsyncSession,
    user_id: int,
    notification_id: int,
) -> NotificationResponse:
    notif = await db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
    )
    if not notif:
        raise NotFoundException("Notification not found")

    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(notif)
    return NotificationResponse.model_validate(notif)


async def mark_all_notifications_read(
    db: AsyncSession,
    user_id: int,
) -> int:
    now = datetime.now(timezone.utc)
    res = await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read == False)
        .values(is_read=True, read_at=now)
    )
    await db.commit()
    return res.rowcount or 0


# ---------------------------------------------------------------------------
# Announcements
# ---------------------------------------------------------------------------
def _build_announcement_response(ann: Announcement) -> AnnouncementResponse:
    author = ann.author
    author_name = author.full_name if author else "Placement Cell"
    author_role = str(author.role) if author else "OFFICER"

    targets = [
        AnnouncementTargetResponse(
            id=t.id,
            target_department_id=t.target_department_id,
            department_name=t.department.name if t.department else None,
            target_batch_id=t.target_batch_id,
            batch_name=t.batch.batch_name if t.batch else None,
        )
        for t in (ann.targets or [])
    ]

    return AnnouncementResponse(
        id=ann.id,
        institution_id=ann.institution_id,
        author_id=ann.author_user_id,
        author_name=author_name,
        author_role=author_role,
        title=ann.title,
        content=ann.content,
        category=ann.category,
        is_pinned=ann.is_pinned,
        target_type=ann.target_type,
        attachment_path=ann.attachment_path,
        attachment_name=ann.attachment_name,
        targets=targets,
        created_at=ann.created_at,
    )


async def create_announcement(
    db: AsyncSession,
    institution_id: int,
    ann_in: AnnouncementCreate,
    current_user: User,
) -> AnnouncementResponse:
    ann = Announcement(
        institution_id=institution_id,
        author_user_id=current_user.id,
        title=ann_in.title.strip(),
        content=ann_in.content.strip(),
        category=ann_in.category,
        is_pinned=ann_in.is_pinned,
        target_type=ann_in.target_type,
    )
    db.add(ann)
    await db.flush()

    if ann_in.target_type == "DEPARTMENT" and ann_in.target_department_ids:
        for dep_id in ann_in.target_department_ids:
            db.add(
                AnnouncementTarget(
                    announcement_id=ann.id,
                    target_department_id=dep_id,
                )
            )
    elif ann_in.target_type == "BATCH" and ann_in.target_batch_ids:
        for batch_id in ann_in.target_batch_ids:
            db.add(
                AnnouncementTarget(
                    announcement_id=ann.id,
                    target_batch_id=batch_id,
                )
            )

    # Broadcast in-app notification if requested
    if ann_in.broadcast_notification:
        student_query = select(StudentProfile.user_id).where(
            StudentProfile.institution_id == institution_id
        )
        if ann_in.target_type == "DEPARTMENT" and ann_in.target_department_ids:
            student_query = student_query.where(
                StudentProfile.department_id.in_(ann_in.target_department_ids)
            )
        elif ann_in.target_type == "BATCH" and ann_in.target_batch_ids:
            student_query = student_query.where(
                StudentProfile.batch_id.in_(ann_in.target_batch_ids)
            )

        target_user_ids = (await db.scalars(student_query)).all()
        now = datetime.now(timezone.utc)
        for u_id in target_user_ids:
            notif = Notification(
                institution_id=institution_id,
                user_id=u_id,
                title=f"Announcement: {ann.title}",
                message=ann.content[:300] + ("..." if len(ann.content) > 300 else ""),
                category="ANNOUNCEMENT",
                action_url=f"/announcements/{ann.id}",
                is_read=False,
            )
            db.add(notif)

    await db.commit()

    loaded = await db.scalar(
        select(Announcement)
        .where(Announcement.id == ann.id)
        .options(
            selectinload(Announcement.author),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.department),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.batch),
        )
    )
    return _build_announcement_response(loaded)


async def list_announcements(
    db: AsyncSession,
    institution_id: int,
    current_user: User,
    category: Optional[str] = None,
) -> List[AnnouncementResponse]:
    query = (
        select(Announcement)
        .where(Announcement.institution_id == institution_id)
        .options(
            selectinload(Announcement.author),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.department),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.batch),
        )
    )

    if category:
        query = query.where(Announcement.category == category)

    query = query.order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc())
    announcements = (await db.scalars(query)).all()

    # Scope filtering for Students
    if current_user.role == UserRole.STUDENT or str(current_user.role) == "STUDENT":
        profile = await db.scalar(
            select(StudentProfile).where(
                StudentProfile.user_id == current_user.id,
                StudentProfile.institution_id == institution_id,
            )
        )
        if not profile:
            return []

        accessible: List[Announcement] = []
        for a in announcements:
            if a.target_type == "ALL":
                accessible.append(a)
            elif a.target_type == "DEPARTMENT":
                if any(t.target_department_id == profile.department_id for t in a.targets):
                    accessible.append(a)
            elif a.target_type == "BATCH":
                if any(t.target_batch_id == profile.batch_id for t in a.targets):
                    accessible.append(a)
        return [_build_announcement_response(a) for a in accessible]

    return [_build_announcement_response(a) for a in announcements]


async def get_announcement(
    db: AsyncSession,
    institution_id: int,
    announcement_id: int,
    current_user: User,
) -> AnnouncementResponse:
    ann = await db.scalar(
        select(Announcement)
        .where(
            Announcement.id == announcement_id,
            Announcement.institution_id == institution_id,
        )
        .options(
            selectinload(Announcement.author),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.department),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.batch),
        )
    )
    if not ann:
        raise NotFoundException("Announcement not found")

    if current_user.role == UserRole.STUDENT or str(current_user.role) == "STUDENT":
        profile = await db.scalar(
            select(StudentProfile).where(
                StudentProfile.user_id == current_user.id,
                StudentProfile.institution_id == institution_id,
            )
        )
        if profile and ann.target_type == "DEPARTMENT":
            if not any(t.target_department_id == profile.department_id for t in ann.targets):
                raise ForbiddenException("This announcement is not intended for your department")
        elif profile and ann.target_type == "BATCH":
            if not any(t.target_batch_id == profile.batch_id for t in ann.targets):
                raise ForbiddenException("This announcement is not intended for your batch")

    return _build_announcement_response(ann)


async def update_announcement(
    db: AsyncSession,
    institution_id: int,
    announcement_id: int,
    update_in: AnnouncementUpdate,
    current_user: User,
) -> AnnouncementResponse:
    ann = await db.scalar(
        select(Announcement)
        .where(
            Announcement.id == announcement_id,
            Announcement.institution_id == institution_id,
        )
        .options(
            selectinload(Announcement.author),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.department),
            selectinload(Announcement.targets).selectinload(AnnouncementTarget.batch),
        )
    )
    if not ann:
        raise NotFoundException("Announcement not found")

    if (
        current_user.role not in (UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)
        and ann.author_user_id != current_user.id
    ):
        raise ForbiddenException("You do not have permission to edit this announcement")

    if update_in.title is not None:
        ann.title = update_in.title.strip()
    if update_in.content is not None:
        ann.content = update_in.content.strip()
    if update_in.category is not None:
        ann.category = update_in.category
    if update_in.is_pinned is not None:
        ann.is_pinned = update_in.is_pinned

    await db.commit()
    await db.refresh(ann)
    return _build_announcement_response(ann)


async def delete_announcement(
    db: AsyncSession,
    institution_id: int,
    announcement_id: int,
    current_user: User,
) -> None:
    ann = await db.scalar(
        select(Announcement).where(
            Announcement.id == announcement_id,
            Announcement.institution_id == institution_id,
        )
    )
    if not ann:
        raise NotFoundException("Announcement not found")

    if (
        current_user.role not in (UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN)
        and ann.author_user_id != current_user.id
    ):
        raise ForbiddenException("You do not have permission to delete this announcement")

    await db.delete(ann)
    await db.commit()