from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class JobPositionCreate(BaseModel):
    role_title: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=5)
    job_type: Optional[str] = Field(default="FULL_TIME")
    employment_type_label: Optional[str] = None
    location: Optional[str] = None
    base_salary: Optional[float] = Field(default=None, ge=0.0)
    variable_salary: Optional[float] = Field(default=None, ge=0.0)
    stocks_value: Optional[float] = Field(default=None, ge=0.0)
    total_ctc: float = Field(default=0.0, ge=0.0, description="Annual Cost to Company in INR")
    ctc_min: Optional[float] = None
    ctc_max: Optional[float] = None
    ctc_display: Optional[str] = None
    stipend_per_month: Optional[float] = None
    joining_date_text: Optional[str] = None
    openings: Optional[int] = None
    required_skills: Optional[List[str]] = Field(default_factory=list)
    salary_annexure: Optional[Dict[str, Any]] = None
    tier_classification: Optional[str] = Field(default="REGULAR")
    bond_details: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="before")
    @classmethod
    def normalize_position(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if not data.get("role_title") and data.get("title"):
                data["role_title"] = data["title"]
            if not data.get("description") or len(str(data.get("description")).strip()) < 5:
                data["description"] = "Standard role responsibilities and specifications."
            if "total_ctc" not in data or data["total_ctc"] is None or data["total_ctc"] == "":
                if data.get("ctc_min"):
                    try:
                        data["total_ctc"] = float(data["ctc_min"])
                    except Exception:
                        data["total_ctc"] = 0.0
                elif data.get("ctc_max"):
                    try:
                        data["total_ctc"] = float(data["ctc_max"])
                    except Exception:
                        data["total_ctc"] = 0.0
                elif data.get("ctc_display"):
                    import re
                    nums = re.findall(r"\d+", str(data["ctc_display"]).replace(",", ""))
                    data["total_ctc"] = float(nums[0]) if nums else 0.0
                else:
                    data["total_ctc"] = 0.0
            else:
                try:
                    data["total_ctc"] = float(data["total_ctc"])
                except Exception:
                    data["total_ctc"] = 0.0
        return data


class JobPositionResponse(BaseModel):
    id: int
    role_title: str
    description: str
    job_type: Optional[str] = "FULL_TIME"
    employment_type_label: Optional[str] = None
    location: Optional[str] = None
    base_salary: Optional[float] = None
    variable_salary: Optional[float] = None
    stocks_value: Optional[float] = None
    total_ctc: float
    ctc_min: Optional[float] = None
    ctc_max: Optional[float] = None
    ctc_display: Optional[str] = None
    stipend_per_month: Optional[float] = None
    joining_date_text: Optional[str] = None
    openings: Optional[int] = None
    required_skills: Optional[List[str]] = []
    salary_annexure: Optional[Dict[str, Any]] = None
    tier_classification: Optional[str] = None
    bond_details: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DriveDocumentResponse(BaseModel):
    id: int
    institution_id: int
    drive_id: int
    document_kind: str
    title: str
    file_path: str
    file_name: str
    file_size_bytes: int
    uploaded_by_user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlacementDriveCreate(BaseModel):
    company_id: int
    title: str = Field(min_length=3, max_length=255)
    subtitle: Optional[str] = Field(default="CAMPUS DRIVE")
    drive_code: str = Field(min_length=3, max_length=50)
    drive_mode: Optional[str] = Field(default="ON_CAMPUS")
    employment_type: str = Field(default="FULL_TIME")
    job_locations: Optional[List[str]] = Field(default_factory=lambda: ["On-Campus"])
    total_vacancies: Optional[int] = Field(default=None, ge=1)
    application_deadline: datetime
    registration_deadline: Optional[datetime] = None
    withdrawal_deadline: Optional[datetime] = None
    drive_date: Optional[date] = None
    company_overview: Optional[str] = None
    selection_process: Optional[str] = None
    bond_required: bool = False
    bond_status_text: Optional[str] = Field(default="NO")
    bond_duration_months: Optional[int] = None
    bond_duration_text: Optional[str] = None
    bond_amount: Optional[float] = None
    bond_amount_text: Optional[str] = None
    bond_details: Optional[str] = None
    other_terms: Optional[str] = None
    min_tenth_percentage: Optional[float] = None
    min_twelfth_percentage: Optional[float] = None
    min_cgpa: Optional[float] = None
    max_active_backlogs: Optional[int] = None
    eligible_batch_ids: Optional[List[int]] = Field(default_factory=list)
    positions: Optional[List[JobPositionCreate]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_drive(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if not data.get("application_deadline") and data.get("deadline"):
                data["application_deadline"] = data["deadline"]
            if not data.get("registration_deadline") and data.get("deadline"):
                data["registration_deadline"] = data["deadline"]
            if not data.get("drive_code") or not str(data.get("drive_code")).strip():
                import time
                cid = data.get("company_id", 1)
                data["drive_code"] = f"DRV-{cid}-{int(time.time())}"
        return data


class JobPositionUpdate(BaseModel):
    id: Optional[int] = None
    role_title: str
    description: Optional[str] = "Standard role responsibilities and specifications."
    job_type: Optional[str] = "FULL_TIME"
    employment_type_label: Optional[str] = None
    location: Optional[str] = None
    base_salary: Optional[float] = None
    variable_salary: Optional[float] = None
    stocks_value: Optional[float] = None
    total_ctc: Optional[float] = 0.0
    ctc_min: Optional[float] = None
    ctc_max: Optional[float] = None
    ctc_display: Optional[str] = None
    stipend_per_month: Optional[float] = None
    joining_date_text: Optional[str] = None
    openings: Optional[int] = None
    required_skills: Optional[List[str]] = Field(default_factory=list)
    salary_annexure: Optional[Dict[str, Any]] = None
    tier_classification: Optional[str] = "REGULAR"
    bond_details: Optional[str] = None


class PlacementDriveUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    subtitle: Optional[str] = None
    company_id: Optional[int] = None
    drive_mode: Optional[str] = None
    employment_type: Optional[str] = None
    job_locations: Optional[List[str]] = None
    total_vacancies: Optional[int] = Field(default=None, ge=1)
    application_deadline: Optional[datetime] = None
    registration_deadline: Optional[datetime] = None
    withdrawal_deadline: Optional[datetime] = None
    drive_date: Optional[date] = None
    company_overview: Optional[str] = None
    selection_process: Optional[str] = None
    bond_required: Optional[bool] = None
    bond_status_text: Optional[str] = None
    bond_duration_months: Optional[int] = None
    bond_duration_text: Optional[str] = None
    bond_amount: Optional[float] = None
    bond_amount_text: Optional[str] = None
    bond_details: Optional[str] = None
    other_terms: Optional[str] = None
    min_tenth_percentage: Optional[float] = None
    min_twelfth_percentage: Optional[float] = None
    min_cgpa: Optional[float] = None
    max_active_backlogs: Optional[int] = None
    eligible_batch_ids: Optional[List[int]] = None
    positions: Optional[List[JobPositionUpdate]] = None
    status: Optional[str] = None


class PlacementDriveResponse(BaseModel):
    id: int
    institution_id: int
    company_id: int
    company_name: str
    company_logo_url: Optional[str] = None
    title: str
    subtitle: str = "CAMPUS DRIVE"
    drive_code: str
    drive_mode: str = "ON_CAMPUS"
    status: str
    employment_type: str
    job_locations: List[str]
    total_vacancies: Optional[int] = None
    application_deadline: datetime
    registration_deadline: Optional[datetime] = None
    withdrawal_deadline: Optional[datetime] = None
    drive_date: Optional[date] = None
    company_overview: Optional[str] = None
    selection_process: Optional[str] = None
    bond_required: bool = False
    bond_status_text: str = "NO"
    bond_duration_months: Optional[int] = None
    bond_duration_text: Optional[str] = None
    bond_amount: Optional[float] = None
    bond_amount_text: Optional[str] = None
    bond_details: Optional[str] = None
    other_terms: Optional[str] = None
    min_tenth_percentage: Optional[float] = None
    min_twelfth_percentage: Optional[float] = None
    min_cgpa: Optional[float] = None
    max_active_backlogs: Optional[int] = None
    details_updated_at: Optional[datetime] = None
    positions: List[JobPositionResponse] = []
    eligible_batch_ids: List[int] = []
    eligible_batch_names: List[str] = []
    eligible_course_names: List[str] = []
    documents: List[DriveDocumentResponse] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DriveStatusTransitionRequest(BaseModel):
    action: str = Field(pattern="^(PUBLISH|CLOSE_REGISTRATION|REOPEN_REGISTRATION|START_PROGRESS|COMPLETE|CANCEL|POSTPONE)$")
    reason: Optional[str] = Field(default=None, max_length=500)


class DriveRecruiterAssignmentRequest(BaseModel):
    recruiter_user_id: int
    can_score_rounds: bool = True
    can_issue_offers: bool = False


class DriveRecruiterResponse(BaseModel):
    id: int
    drive_id: int
    recruiter_user_id: int
    recruiter_name: str
    recruiter_email: str
    can_score_rounds: bool
    can_issue_offers: bool

    model_config = ConfigDict(from_attributes=True)