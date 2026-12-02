from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class OfferPackageComponentCreate(BaseModel):
    component_name: str = Field(..., min_length=2, max_length=100)
    amount: float = Field(..., ge=0.0)
    is_fixed: bool = True


class OfferPackageComponentResponse(BaseModel):
    id: int
    component_name: str
    amount: float
    is_fixed: bool

    model_config = ConfigDict(from_attributes=True)


class OfferDocumentResponse(BaseModel):
    id: int
    offer_id: int
    document_type: str
    file_path: str
    file_name: str
    file_size_bytes: int
    mime_type: str
    is_verified: bool
    verified_by_user_id: Optional[int] = None
    verified_by_name: Optional[str] = None
    verified_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JoiningRecordResponse(BaseModel):
    id: int
    offer_id: int
    status: str
    actual_joining_date: Optional[date] = None
    confirmation_notes: Optional[str] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OfferCreate(BaseModel):
    student_id: int
    job_position_id: int
    total_ctc: float = Field(..., gt=0.0)
    decision_deadline: datetime
    expected_joining_date: Optional[date] = None
    offer_status: str = Field(default="ISSUED", pattern="^(DRAFT|ISSUED)$")
    package_components: Optional[List[OfferPackageComponentCreate]] = []


class OfferUpdate(BaseModel):
    total_ctc: Optional[float] = Field(None, gt=0.0)
    decision_deadline: Optional[datetime] = None
    expected_joining_date: Optional[date] = None
    offer_status: Optional[str] = Field(None, pattern="^(DRAFT|ISSUED)$")


class OfferResponse(BaseModel):
    id: int
    drive_id: int
    drive_title: str
    company_name: str
    job_position_id: int
    role_title: str
    student_id: int
    student_name: str
    roll_number: str
    department_name: Optional[str] = None
    total_ctc: float
    offer_status: str
    issued_at: datetime
    decision_deadline: datetime
    student_decision_at: Optional[datetime] = None
    student_decision_notes: Optional[str] = None
    expected_joining_date: Optional[date] = None
    revocation_reason: Optional[str] = None
    package_components: List[OfferPackageComponentResponse] = []
    documents: List[OfferDocumentResponse] = []
    joining_record: Optional[JoiningRecordResponse] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OfferAcceptRequest(BaseModel):
    notes: Optional[str] = None


class OfferDeclineRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class OfferRevokeRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class JoiningStatusUpdateRequest(BaseModel):
    status: str = Field(
        ...,
        pattern="^(AWAITING_ONBOARDING|JOINED|DECLINED_POST_ACCEPTANCE|OFFER_REVOKED_BY_COMPANY)$",
    )
    actual_joining_date: Optional[date] = None
    confirmation_notes: Optional[str] = None


class JoiningTrackerItemResponse(BaseModel):
    offer_id: int
    student_id: int
    student_name: str
    roll_number: str
    department_name: Optional[str] = None
    company_name: str
    drive_title: str
    role_title: str
    total_ctc: float
    offer_status: str
    joining_status: str
    expected_joining_date: Optional[date] = None
    actual_joining_date: Optional[date] = None
    has_signed_document: bool = False
    is_document_verified: bool = False
    confirmation_notes: Optional[str] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)