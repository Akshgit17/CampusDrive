from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class InstitutionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    code: str = Field(min_length=2, max_length=50)
    subdomain: str = Field(min_length=2, max_length=100)
    seat_limit: int = Field(default=1000, ge=10)
    subscription_tier: str = Field(default="PRO")
    primary_color: Optional[str] = Field(default="#2E5BFF", max_length=20)
    # Optional Primary Placement Officer (Institution Admin) provisioned at onboarding
    tpo_name: Optional[str] = Field(default=None, max_length=255)
    tpo_email: Optional[EmailStr] = None
    tpo_password: Optional[str] = Field(default=None, min_length=8)


class InstitutionPublicItem(BaseModel):
    id: int
    name: str
    code: str
    subdomain: str

    model_config = ConfigDict(from_attributes=True)


class InstitutionAdminCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8)
    role: str = Field(default="INSTITUTION_ADMIN")


class InstitutionAdminResponse(BaseModel):
    id: int
    institution_id: Optional[int] = None
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InstitutionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    logo_url: Optional[str] = Field(default=None, max_length=500)
    primary_color: Optional[str] = Field(default=None, max_length=20)
    custom_domain: Optional[str] = Field(default=None, max_length=255)
    status: Optional[str] = None
    seat_limit: Optional[int] = Field(default=None, ge=10)


class InstitutionResponse(BaseModel):
    id: int
    name: str
    code: str
    subdomain: str
    custom_domain: Optional[str] = None
    status: str
    subscription_tier: str
    seat_limit: int
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    created_at: datetime
    primary_tpo_name: Optional[str] = None
    primary_tpo_email: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class InstitutionSettingsUpdate(BaseModel):
    academic_year_current: Optional[str] = Field(default=None, max_length=20)
    allow_student_reschedule_requests: Optional[bool] = None
    allow_student_opt_out: Optional[bool] = None
    require_faculty_approval_for_profile_edit: Optional[bool] = None
    max_active_applications_per_student: Optional[int] = Field(default=None, ge=1)


class InstitutionSettingsResponse(BaseModel):
    id: int
    institution_id: int
    academic_year_current: str
    allow_student_reschedule_requests: bool
    allow_student_opt_out: bool
    require_faculty_approval_for_profile_edit: bool
    max_active_applications_per_student: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    code: str = Field(min_length=1, max_length=20)


class DepartmentResponse(BaseModel):
    id: int
    institution_id: int
    name: str
    code: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DegreeProgramCreate(BaseModel):
    department_id: int
    name: str = Field(min_length=2, max_length=255)
    graduation_level: str = "UNDERGRADUATE"
    duration_years: int = Field(default=4, ge=1, le=6)


class DegreeProgramResponse(BaseModel):
    id: int
    department_id: int
    institution_id: int
    name: str
    graduation_level: str
    duration_years: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AcademicBatchCreate(BaseModel):
    degree_program_id: int
    graduation_year: int = Field(ge=2020, le=2040)
    batch_name: str = Field(min_length=2, max_length=100)


class AcademicBatchResponse(BaseModel):
    id: int
    institution_id: int
    degree_program_id: int
    graduation_year: int
    batch_name: str
    is_placement_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CoordinatorAssignmentRequest(BaseModel):
    user_id: int
    department_id: int
    can_verify_academics: bool = True