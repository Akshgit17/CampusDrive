from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CompanyDirectCreate(BaseModel):
    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: Optional[str] = Field(default=None, max_length=255)
    website: str = Field(min_length=3, max_length=255)
    industry: str = Field(default="Information Technology & Services", max_length=100)
    description: Optional[str] = None
    contact_person: Optional[str] = Field(default=None, max_length=255)
    contact_email: Optional[str] = Field(default=None, max_length=255)
    contact_phone: Optional[str] = Field(default=None, max_length=50)
    partnership_tier: str = Field(default="STANDARD")
    mode: str = Field(default="MANAGED")
    create_portal_login: bool = False
    login_password: Optional[str] = Field(default=None, min_length=8)


class CompanyGrantAccessRequest(BaseModel):
    contact_person: str = Field(min_length=2, max_length=255)
    contact_email: EmailStr
    password: Optional[str] = Field(default=None, min_length=8)
    send_invite_only: bool = False


class CompanyInvitationCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=255)
    contact_email: str = Field(min_length=5, max_length=255)
    contact_person: Optional[str] = Field(default=None, max_length=255)


class CompanyInvitationResponse(BaseModel):
    id: int
    institution_id: int
    company_name: str
    contact_email: str
    contact_person: Optional[str] = None
    status: str
    invitation_token: Optional[str] = None
    expires_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CompanyInvitationValidationResponse(BaseModel):
    is_valid: bool
    company_name: str
    contact_email: str
    institution_id: int
    institution_name: str
    expires_at: datetime


class AcceptInvitationRequest(BaseModel):
    admin_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    phone_number: Optional[str] = Field(default=None, max_length=50)
    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: Optional[str] = Field(default=None, max_length=255)
    business_type: str = Field(default="PRIVATE_LIMITED")
    registration_number: Optional[str] = Field(default=None, max_length=100)
    pan: Optional[str] = Field(default=None, max_length=20)
    gstin: Optional[str] = Field(default=None, max_length=20)
    website: str = Field(min_length=3, max_length=255)
    industry: str = Field(min_length=2, max_length=100)
    description: Optional[str] = None


class CompanyResponse(BaseModel):
    id: int
    legal_name: str
    trade_name: Optional[str] = None
    business_type: str
    registration_number: Optional[str] = None
    pan: Optional[str] = None
    gstin: Optional[str] = None
    website: str
    industry: str
    description: Optional[str] = None
    logo_url: Optional[str] = None
    global_status: str
    partnership_status: Optional[str] = None
    partnership_tier: Optional[str] = None
    created_at: datetime
    contact_person: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    mode: Optional[str] = "MANAGED"
    has_active_recruiter: Optional[bool] = False
    active_drives_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class CompanyVerificationSubmit(BaseModel):
    registration_number: str = Field(min_length=5, max_length=100)
    pan: str = Field(min_length=10, max_length=10)
    gstin: Optional[str] = Field(default=None, max_length=20)
    trade_license: Optional[str] = Field(default=None, max_length=100)


class CompanyVerificationRequestResponse(BaseModel):
    id: int
    company_id: int
    status: str
    review_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PartnershipApprovalRequest(BaseModel):
    action: str = Field(pattern="^(APPROVE|REJECT|SUSPEND)$")
    partnership_tier: str = Field(default="STANDARD")
    notes: Optional[str] = Field(default=None, max_length=500)


class RecruiterInviteRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: str = Field(min_length=5, max_length=255)
    phone_number: Optional[str] = Field(default=None, max_length=50)
    company_role: str = Field(default="RECRUITER_MEMBER")


class CompanyMemberResponse(BaseModel):
    id: int
    company_id: int
    user_id: int
    full_name: str
    email: str
    phone_number: Optional[str] = None
    company_role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CandidateDataAccessLogResponse(BaseModel):
    id: int
    recruiter_user_id: int
    recruiter_name: str
    student_profile_id: int
    student_roll_number: str
    drive_id: Optional[int] = None
    access_type: str
    ip_address: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)