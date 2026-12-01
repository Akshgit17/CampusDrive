from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ApplicationSubmitRequest(BaseModel):
    drive_id: Optional[int] = None
    job_position_id: Optional[int] = None
    resume_document_id: Optional[int] = None
    details_acknowledged: bool = True
    bond_acknowledged: bool = False


class ApplicationSwitchResumeRequest(BaseModel):
    resume_document_id: int


class ApplicationWithdrawRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)


class ApplicationStageTransitionRequest(BaseModel):
    to_stage: str = Field(
        ...,
        pattern="^(APPLIED|SHORTLISTED|IN_ASSESSMENT|IN_INTERVIEW|SELECTED|OFFER_ISSUED|OFFER_ACCEPTED|OFFER_DECLINED|REJECTED|ON_HOLD)$",
    )
    notes: Optional[str] = None


class BulkStageTransitionRequest(BaseModel):
    application_ids: List[int] = Field(..., min_length=1)
    to_stage: str = Field(
        ...,
        pattern="^(APPLIED|SHORTLISTED|IN_ASSESSMENT|IN_INTERVIEW|SELECTED|OFFER_ISSUED|OFFER_ACCEPTED|OFFER_DECLINED|REJECTED|ON_HOLD)$",
    )
    notes: Optional[str] = None


class ApplicationStageHistoryResponse(BaseModel):
    id: int
    application_id: int
    from_stage: Optional[str] = None
    to_stage: str
    changed_by_user_id: int
    changed_by_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationResponse(BaseModel):
    id: int
    drive_id: int
    drive_title: str
    company_name: str
    student_id: int
    student_name: str
    student_roll_number: str
    student_department: str
    student_cgpa: float
    job_position_id: Optional[int] = None
    job_position_title: Optional[str] = None
    resume_document_id: int
    resume_title: str
    status: str
    applied_at: datetime
    details_acknowledged_at: Optional[datetime] = None
    bond_acknowledged_at: Optional[datetime] = None
    source: str = "MANUAL"
    withdrawn_at: Optional[datetime] = None
    withdrawal_reason: Optional[str] = None
    total_ctc: float = 0.0
    stage_history: List[ApplicationStageHistoryResponse] = []

    model_config = ConfigDict(from_attributes=True)


class RoleRegistrationBreakdown(BaseModel):
    position_id: int
    role_title: str
    employment_type: Optional[str] = None
    openings: Optional[int] = None
    registered_count: int = 0
    percentage_of_total: float = 0.0


class CandidatePipelineItem(BaseModel):
    application_id: int
    student_id: int
    student_name: str
    roll_number: str
    department_code: str
    current_cgpa: float
    active_backlogs: int
    job_position_id: Optional[int] = None
    job_position_title: Optional[str] = None
    resume_document_id: Optional[int] = None
    resume_title: Optional[str] = None
    resume_url: Optional[str] = None
    status: str
    availability_status: str = "AVAILABLE"  # AVAILABLE, INTERVIEWING_ELSEWHERE, OFFER_HELD
    held_offer_summary: Optional[str] = None
    applied_at: datetime
    stage_updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DrivePipelineResponse(BaseModel):
    drive_id: int
    drive_title: str
    company_id: Optional[int] = None
    company_name: Optional[str] = None
    company_logo_url: Optional[str] = None
    drive_code: Optional[str] = None
    status: Optional[str] = None
    total_registered: int = 0
    total_applicants: int = 0  # kept for backwards compatibility with tests
    roles_breakdown: List[RoleRegistrationBreakdown] = []
    stages_count: Dict[str, int]
    candidates: List[CandidatePipelineItem] = []