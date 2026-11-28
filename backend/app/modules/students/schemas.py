from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class SemesterResultCreate(BaseModel):
    semester_number: int = Field(ge=1, le=10)
    sgpa: float = Field(ge=0.0, le=10.0)
    cgpa_until_semester: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    credits_registered: Optional[int] = Field(default=20, ge=1, le=50)
    credits_earned: Optional[int] = Field(default=20, ge=0, le=50)
    backlogs_in_semester: Optional[int] = Field(default=0, ge=0)
    cleared_backlogs: Optional[int] = Field(default=0, ge=0)
    marksheet_document_id: Optional[int] = None


class SemesterResultResponse(BaseModel):
    id: int
    semester_number: int
    sgpa: float
    cgpa_until_semester: Optional[float] = None
    credits_registered: int = 20
    credits_earned: int = 20
    backlogs_in_semester: int = 0
    cleared_backlogs: int = 0
    marksheet_document_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class AcademicRecordResponse(BaseModel):
    id: int
    current_cgpa: float
    cgpa: Optional[float] = None
    tenth_percentage: float
    tenth_board: Optional[str] = None
    tenth_passing_year: Optional[int] = None
    twelfth_percentage: Optional[float] = None
    twelfth_board: Optional[str] = None
    twelfth_passing_year: Optional[int] = None
    diploma_percentage: Optional[float] = None
    college_percentage: Optional[float] = None
    active_backlogs: int
    historical_backlogs: int
    is_locked_for_editing: bool
    semester_results: List[SemesterResultResponse] = []

    model_config = ConfigDict(from_attributes=True)


class AcademicRecordUpdate(BaseModel):
    current_cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    tenth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    tenth_board: Optional[str] = Field(default=None, max_length=100)
    tenth_passing_year: Optional[int] = Field(default=None, ge=1990, le=2040)
    twelfth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    twelfth_board: Optional[str] = Field(default=None, max_length=100)
    twelfth_passing_year: Optional[int] = Field(default=None, ge=1990, le=2040)
    diploma_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    college_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    active_backlogs: Optional[int] = Field(default=None, ge=0)
    dead_backlogs: Optional[int] = Field(default=None, ge=0)
    historical_backlogs: Optional[int] = Field(default=None, ge=0)


class StudentProfileCreate(BaseModel):
    department_id: int
    batch_id: int
    roll_number: str = Field(min_length=2, max_length=100)
    gender: Optional[str] = Field(default=None, max_length=20)
    date_of_birth: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=50)
    skills: Optional[List[str]] = Field(default_factory=list)
    linkedin_url: Optional[str] = Field(default=None, max_length=500)
    github_url: Optional[str] = Field(default=None, max_length=500)
    portfolio_url: Optional[str] = Field(default=None, max_length=500)
    # Initial academic marks
    current_cgpa: float = Field(ge=0.0, le=10.0)
    tenth_percentage: float = Field(ge=0.0, le=100.0)
    twelfth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    diploma_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    active_backlogs: int = Field(default=0, ge=0)
    historical_backlogs: int = Field(default=0, ge=0)


class StudentProfileUpdate(BaseModel):
    gender: Optional[str] = Field(default=None, max_length=20)
    date_of_birth: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=50)
    skills: Optional[List[str]] = None
    linkedin_url: Optional[str] = Field(default=None, max_length=500)
    github_url: Optional[str] = Field(default=None, max_length=500)
    portfolio_url: Optional[str] = Field(default=None, max_length=500)
    is_opted_out: Optional[bool] = None
    opt_out_reason: Optional[str] = Field(default=None, max_length=500)


class StudentDocumentResponse(BaseModel):
    id: int
    document_type: str
    title: str
    file_path: str
    file_size_bytes: int
    mime_type: str
    is_default_resume: bool
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProfileChangeRequestCreate(BaseModel):
    field_name: str = Field(min_length=2, max_length=100)
    new_value: str = Field(min_length=1, max_length=255)
    reason: str = Field(min_length=5, max_length=500)


class ProfileChangeRequestResponse(BaseModel):
    id: int
    student_id: int
    field_name: str
    old_value: str
    new_value: str
    reason: str
    status: str
    reviewed_by_user_id: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChangeRequestReviewAction(BaseModel):
    action: str = Field(pattern="^(APPROVE|REJECT)$")
    review_notes: Optional[str] = Field(default=None, max_length=500)


class AcademicVerificationRequest(BaseModel):
    student_id: int
    action: str = Field(pattern="^(APPROVE_AND_LOCK|FLAG_DISCREPANCY)$")
    notes: Optional[str] = Field(default=None, max_length=500)


class StudentAcademicDetailsUpdate(BaseModel):
    tenth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    tenth_board: Optional[str] = Field(default=None, max_length=100)
    tenth_school_name: Optional[str] = Field(default=None, max_length=255)
    tenth_roll_number: Optional[str] = Field(default=None, max_length=100)
    tenth_passing_year: Optional[int] = Field(default=None, ge=1990, le=2040)
    twelfth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    twelfth_board: Optional[str] = Field(default=None, max_length=100)
    twelfth_school_name: Optional[str] = Field(default=None, max_length=255)
    twelfth_stream: Optional[str] = Field(default=None, max_length=100)
    twelfth_roll_number: Optional[str] = Field(default=None, max_length=100)
    twelfth_passing_year: Optional[int] = Field(default=None, ge=1990, le=2040)
    degree_name: Optional[str] = Field(default=None, max_length=100)
    current_semester: Optional[int] = Field(default=None, ge=1, le=10)
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    college_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    active_backlogs: Optional[int] = Field(default=None, ge=0)
    dead_backlogs: Optional[int] = Field(default=None, ge=0)
    semester_results: Optional[List[SemesterResultCreate]] = None


class StudentVerificationReview(BaseModel):
    decision: str = Field(pattern="^(VERIFIED|CHANGES_REQUESTED)$")
    notes: Optional[str] = Field(default=None, max_length=1000)


class StudentProfileResponse(BaseModel):
    id: int
    user_id: int
    institution_id: int
    department_id: int
    batch_id: int
    roll_number: str
    full_name: str
    email: str
    phone_number: Optional[str] = None
    gender: Optional[str] = None
    date_of_birth: Optional[date] = None
    category: Optional[str] = None
    skills: List[str] = []
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    is_opted_out: bool
    opt_out_reason: Optional[str] = None
    is_verified: bool
    verified_at: Optional[datetime] = None
    tenth_percentage: Optional[float] = None
    tenth_board: Optional[str] = None
    tenth_school_name: Optional[str] = None
    tenth_roll_number: Optional[str] = None
    tenth_passing_year: Optional[int] = None
    twelfth_percentage: Optional[float] = None
    twelfth_board: Optional[str] = None
    twelfth_school_name: Optional[str] = None
    twelfth_stream: Optional[str] = None
    twelfth_roll_number: Optional[str] = None
    twelfth_passing_year: Optional[int] = None
    degree_name: Optional[str] = None
    current_semester: Optional[int] = 6
    cgpa: Optional[float] = None
    college_percentage: Optional[float] = None
    active_backlogs: int = 0
    dead_backlogs: int = 0
    verification_status: str = "DRAFT"
    verification_notes: Optional[str] = None
    placement_status: str = "UNPLACED"
    department_name: Optional[str] = None
    batch_name: Optional[str] = None
    academic_record: Optional[AcademicRecordResponse] = None
    documents: List[StudentDocumentResponse] = []
    profile_strength_percent: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BulkImportRowError(BaseModel):
    row_number: int
    roll_number: Optional[str] = None
    email: Optional[str] = None
    field: Optional[str] = None
    message: str


class BulkImportResponse(BaseModel):
    total_rows: int
    valid_rows_count: int
    error_rows_count: int
    imported_count: int
    is_dry_run: bool
    errors: List[BulkImportRowError] = []
    sample_preview: List[Dict[str, Any]] = []