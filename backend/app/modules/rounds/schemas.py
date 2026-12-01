from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class RecruitmentRoundCreate(BaseModel):
    round_number: int = Field(..., ge=1)
    name: str = Field(..., min_length=2, max_length=255)
    round_type: str = Field(
        ...,
        pattern="^(PRE_PLACEMENT_TALK|RESUME_SCREENING|ONLINE_TEST|TECHNICAL_INTERVIEW|HR_INTERVIEW|GROUP_DISCUSSION|FINAL_INTERVIEW)$",
    )
    description: Optional[str] = None
    cutoff_score: Optional[float] = Field(None, ge=0.0)
    scheduled_date: Optional[date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue_mode: Optional[str] = "OFFLINE"
    venue_location: Optional[str] = None
    meeting_link: Optional[str] = None
    instructions: Optional[str] = None
    status: Optional[str] = "SCHEDULED"


class RecruitmentRoundUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    cutoff_score: Optional[float] = Field(None, ge=0.0)
    is_completed: Optional[bool] = None
    scheduled_date: Optional[date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue_mode: Optional[str] = None
    venue_location: Optional[str] = None
    meeting_link: Optional[str] = None
    instructions: Optional[str] = None
    status: Optional[str] = None


class CandidateRoundResultCreate(BaseModel):
    application_id: int
    score: Optional[float] = Field(None, ge=0.0)
    result_status: str = Field(default="PENDING", pattern="^(PENDING|PASSED|FAILED|ABSENT)$")
    evaluator_feedback: Optional[str] = None


class CandidateRoundResultUpdate(BaseModel):
    score: Optional[float] = Field(None, ge=0.0)
    result_status: str = Field(..., pattern="^(PENDING|PASSED|FAILED|ABSENT)$")
    evaluator_feedback: Optional[str] = None


class CandidateRoundResultResponse(BaseModel):
    id: int
    round_id: int
    application_id: int
    student_id: int
    student_name: str
    roll_number: str
    score: Optional[float] = None
    result_status: str
    evaluator_feedback: Optional[str] = None
    reviewed_by_user_id: Optional[int] = None
    reviewed_by_name: Optional[str] = None
    attendance_status: str = "UNMARKED"
    checked_in_at: Optional[datetime] = None
    attendance_notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class RecruitmentRoundResponse(BaseModel):
    id: int
    drive_id: int
    round_number: int
    name: str
    round_type: str
    description: Optional[str] = None
    cutoff_score: Optional[float] = None
    is_completed: bool
    scheduled_date: Optional[date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue_mode: str = "OFFLINE"
    venue_location: Optional[str] = None
    meeting_link: Optional[str] = None
    instructions: Optional[str] = None
    status: str = "SCHEDULED"
    total_candidates: int = 0
    passed_count: int = 0
    failed_count: int = 0
    pending_count: int = 0
    absent_count: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BulkScoreImportResult(BaseModel):
    total_rows: int
    success_count: int
    passed_count: int
    failed_count: int
    absent_count: int
    errors: List[str] = []


class StudentRoundTimelineItem(BaseModel):
    round_id: int
    round_number: int
    name: str
    round_type: str
    description: Optional[str] = None
    scheduled_date: Optional[date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue_mode: str = "OFFLINE"
    venue_location: Optional[str] = None
    meeting_link: Optional[str] = None
    instructions: Optional[str] = None
    round_status: str = "SCHEDULED"
    candidate_status: Optional[str] = None  # NOT_REACHED, PENDING, PASSED, FAILED, ABSENT
    attendance_status: str = "UNMARKED"
    score: Optional[float] = None
    evaluator_feedback: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StudentDriveTimelineResponse(BaseModel):
    drive_id: int
    drive_title: str
    company_name: str
    application_id: Optional[int] = None
    application_status: Optional[str] = None
    rounds: List[StudentRoundTimelineItem] = []


class CandidateAttendanceItem(BaseModel):
    result_id: int
    round_id: int
    application_id: int
    student_id: int
    student_name: str
    roll_number: str
    department_code: str
    job_position_title: Optional[str] = None
    attendance_status: str = "UNMARKED"  # UNMARKED, PRESENT, ABSENT, EXCUSED
    checked_in_at: Optional[datetime] = None
    marked_by_user_id: Optional[int] = None
    marked_by_name: Optional[str] = None
    attendance_notes: Optional[str] = None
    score: Optional[float] = None
    result_status: str = "PENDING"

    model_config = ConfigDict(from_attributes=True)


class RoundAttendanceRosterResponse(BaseModel):
    round_id: int
    round_number: int
    round_name: str
    round_type: str
    scheduled_date: Optional[date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue_mode: str = "OFFLINE"
    venue_location: Optional[str] = None
    meeting_link: Optional[str] = None
    instructions: Optional[str] = None
    total_candidates: int = 0
    present_count: int = 0
    absent_count: int = 0
    excused_count: int = 0
    unmarked_count: int = 0
    turnout_percentage: float = 0.0
    candidates: List[CandidateAttendanceItem] = []


class CandidateAttendanceUpdateRequest(BaseModel):
    attendance_status: str = Field(..., pattern="^(UNMARKED|PRESENT|ABSENT|EXCUSED)$")
    attendance_notes: Optional[str] = None


class BulkAttendanceUpdateRequest(BaseModel):
    application_ids: List[int] = Field(..., min_length=1)
    attendance_status: str = Field(..., pattern="^(UNMARKED|PRESENT|ABSENT|EXCUSED)$")
    attendance_notes: Optional[str] = None