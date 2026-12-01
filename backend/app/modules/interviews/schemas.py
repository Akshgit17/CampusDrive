from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class InterviewVenueCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    building: Optional[str] = Field(None, max_length=100)
    capacity: int = Field(default=1, ge=1)


class InterviewVenueUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    building: Optional[str] = Field(None, max_length=100)
    capacity: Optional[int] = Field(None, ge=1)
    is_active: Optional[bool] = None


class InterviewVenueResponse(BaseModel):
    id: int
    institution_id: int
    name: str
    building: Optional[str] = None
    capacity: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InterviewPanelistCreate(BaseModel):
    panelist_name: str = Field(..., min_length=2, max_length=255)
    panelist_email: Optional[str] = Field(None, max_length=255)
    role_description: Optional[str] = Field(None, max_length=255)
    user_id: Optional[int] = None


class InterviewPanelistResponse(BaseModel):
    id: int
    session_id: int
    panelist_name: str
    panelist_email: Optional[str] = None
    role_description: Optional[str] = None
    user_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class CandidateAttendanceUpdate(BaseModel):
    attendance_status: str = Field(
        ...,
        pattern="^(SCHEDULED|CHECKED_IN|IN_INTERVIEW|COMPLETED|ABSENT)$",
    )
    notes: Optional[str] = None


class BulkAttendanceUpdateRequest(BaseModel):
    candidate_ids: List[int] = Field(..., min_length=1)
    attendance_status: str = Field(
        ...,
        pattern="^(SCHEDULED|CHECKED_IN|IN_INTERVIEW|COMPLETED|ABSENT)$",
    )
    notes: Optional[str] = None


class SessionCandidateAddRequest(BaseModel):
    application_ids: List[int] = Field(..., min_length=1)


class SessionCandidateResponse(BaseModel):
    id: int
    session_id: int
    application_id: int
    student_id: int
    student_name: str
    roll_number: str
    department_name: Optional[str] = None
    queue_order: int
    attendance_status: str
    checked_in_at: Optional[datetime] = None
    interview_started_at: Optional[datetime] = None
    interview_completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    marked_by_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class InterviewSessionCreate(BaseModel):
    drive_id: int
    round_id: Optional[int] = None
    venue_id: Optional[int] = None
    session_title: str = Field(..., min_length=2, max_length=255)
    session_type: str = Field(
        default="TECHNICAL_INTERVIEW",
        pattern="^(PRE_PLACEMENT_TALK|ONLINE_TEST|GROUP_DISCUSSION|TECHNICAL_INTERVIEW|HR_INTERVIEW|FINAL_INTERVIEW|OTHER)$",
    )
    session_date: date
    session_window: str = Field(
        default="MORNING",
        pattern="^(MORNING|AFTERNOON|EVENING|FULL_DAY|CUSTOM)$",
    )
    window_start: Optional[str] = None
    window_end: Optional[str] = None
    interview_mode: str = Field(
        default="IN_PERSON",
        pattern="^(IN_PERSON|VIRTUAL|HYBRID)$",
    )
    meeting_link: Optional[str] = None
    instructions: Optional[str] = None
    initial_application_ids: Optional[List[int]] = None
    panelists: Optional[List[InterviewPanelistCreate]] = None


class InterviewSessionUpdate(BaseModel):
    session_title: Optional[str] = Field(None, min_length=2, max_length=255)
    venue_id: Optional[int] = None
    session_date: Optional[date] = None
    session_window: Optional[str] = Field(
        None,
        pattern="^(MORNING|AFTERNOON|EVENING|FULL_DAY|CUSTOM)$",
    )
    window_start: Optional[str] = None
    window_end: Optional[str] = None
    interview_mode: Optional[str] = Field(
        None,
        pattern="^(IN_PERSON|VIRTUAL|HYBRID)$",
    )
    meeting_link: Optional[str] = None
    status: Optional[str] = Field(
        None,
        pattern="^(SCHEDULED|IN_PROGRESS|COMPLETED|CANCELLED)$",
    )
    instructions: Optional[str] = None


class InterviewSessionResponse(BaseModel):
    id: int
    institution_id: int
    drive_id: int
    drive_title: str
    company_name: str
    round_id: Optional[int] = None
    round_name: Optional[str] = None
    venue_id: Optional[int] = None
    venue_name: Optional[str] = None
    session_title: str
    session_type: str
    session_date: date
    session_window: str
    window_start: Optional[str] = None
    window_end: Optional[str] = None
    interview_mode: str
    meeting_link: Optional[str] = None
    status: str
    instructions: Optional[str] = None
    total_candidates: int = 0
    scheduled_count: int = 0
    checked_in_count: int = 0
    in_interview_count: int = 0
    completed_count: int = 0
    absent_count: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LiveAttendanceStats(BaseModel):
    total_candidates: int = 0
    scheduled_count: int = 0
    checked_in_count: int = 0
    in_interview_count: int = 0
    completed_count: int = 0
    absent_count: int = 0


class LiveAttendanceCockpitResponse(BaseModel):
    session: InterviewSessionResponse
    stats: LiveAttendanceStats
    candidates: List[SessionCandidateResponse]


class SessionConflictCheckRequest(BaseModel):
    session_date: date
    session_window: str = Field(
        ...,
        pattern="^(MORNING|AFTERNOON|EVENING|FULL_DAY|CUSTOM)$",
    )
    candidate_application_ids: List[int] = []
    venue_id: Optional[int] = None
    exclude_session_id: Optional[int] = None


class ConflictItem(BaseModel):
    conflict_type: str  # STUDENT_OVERLAP, VENUE_OVERLAP
    details: str
    student_id: Optional[int] = None
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    conflicting_session_id: int
    conflicting_session_title: str
    conflicting_drive_title: str


class SessionConflictCheckResponse(BaseModel):
    has_conflict: bool
    conflicts: List[ConflictItem]


class StudentSessionScheduleItem(BaseModel):
    candidate_id: int
    session_id: int
    drive_id: int
    drive_title: str
    company_name: str
    round_name: Optional[str] = None
    session_title: str
    session_type: str
    session_date: date
    session_window: str
    window_start: Optional[str] = None
    window_end: Optional[str] = None
    interview_mode: str
    meeting_link: Optional[str] = None
    venue_name: Optional[str] = None
    venue_building: Optional[str] = None
    instructions: Optional[str] = None
    queue_order: int
    attendance_status: str
    checked_in_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)