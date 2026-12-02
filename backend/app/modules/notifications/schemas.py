from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    category: str
    action_url: Optional[str] = None
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationListResponse(BaseModel):
    notifications: List[NotificationResponse]
    unread_count: int
    total_count: int


class AnnouncementTargetCreate(BaseModel):
    target_department_id: Optional[int] = None
    target_batch_id: Optional[int] = None


class AnnouncementTargetResponse(BaseModel):
    id: int
    target_department_id: Optional[int] = None
    department_name: Optional[str] = None
    target_batch_id: Optional[int] = None
    batch_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class AnnouncementCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=5)
    category: str = Field(
        default="GENERAL",
        pattern="^(GENERAL|DRIVE_UPDATE|POLICY_ALERT|URGENT|EVENT)$",
    )
    is_pinned: bool = False
    target_type: str = Field(
        default="ALL",
        pattern="^(ALL|DEPARTMENT|BATCH)$",
    )
    target_department_ids: Optional[List[int]] = []
    target_batch_ids: Optional[List[int]] = []
    broadcast_notification: bool = True


class AnnouncementUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=255)
    content: Optional[str] = Field(None, min_length=5)
    category: Optional[str] = Field(
        None,
        pattern="^(GENERAL|DRIVE_UPDATE|POLICY_ALERT|URGENT|EVENT)$",
    )
    is_pinned: Optional[bool] = None


class AnnouncementResponse(BaseModel):
    id: int
    institution_id: int
    author_id: int
    author_name: str
    author_role: str
    title: str
    content: str
    category: str
    is_pinned: bool
    target_type: str
    attachment_path: Optional[str] = None
    attachment_name: Optional[str] = None
    targets: List[AnnouncementTargetResponse] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)