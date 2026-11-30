from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PolicyTierBandCreate(BaseModel):
    tier_name: str = Field(..., min_length=2, max_length=100)
    min_ctc: float = Field(..., ge=0.0)
    max_ctc: Optional[float] = Field(None, ge=0.0)
    order_rank: int = Field(..., ge=1)
    max_offers_in_tier: int = Field(default=1, ge=1)


class PolicyTierBandResponse(BaseModel):
    id: int
    policy_id: int
    tier_name: str
    min_ctc: float
    max_ctc: Optional[float] = None
    order_rank: int
    max_offers_in_tier: int

    model_config = ConfigDict(from_attributes=True)


class PlacementPolicyCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=255)
    description: Optional[str] = None
    one_offer_rule: bool = True
    max_offers_allowed: int = Field(default=1, ge=1)
    max_active_applications: int = Field(default=5, ge=0)
    allow_dream_upgrade: bool = True
    dream_upgrade_multiplier: Optional[float] = Field(default=1.50, ge=1.0)
    enforce_debarment: bool = True
    tier_bands: List[PolicyTierBandCreate] = []


class PlacementPolicyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=255)
    description: Optional[str] = None
    is_active: Optional[bool] = None
    one_offer_rule: Optional[bool] = None
    max_offers_allowed: Optional[int] = Field(None, ge=1)
    max_active_applications: Optional[int] = Field(None, ge=0)
    allow_dream_upgrade: Optional[bool] = None
    dream_upgrade_multiplier: Optional[float] = Field(None, ge=1.0)
    enforce_debarment: Optional[bool] = None
    tier_bands: Optional[List[PolicyTierBandCreate]] = None


class PlacementPolicyResponse(BaseModel):
    id: int
    institution_id: int
    name: str
    description: Optional[str] = None
    policy_document_path: Optional[str] = None
    policy_document_name: Optional[str] = None
    is_active: bool
    one_offer_rule: bool
    max_offers_allowed: int
    max_active_applications: int
    allow_dream_upgrade: bool
    dream_upgrade_multiplier: Optional[float] = None
    enforce_debarment: bool
    tier_bands: List[PolicyTierBandResponse] = []
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class StudentPlacementStatusResponse(BaseModel):
    id: int
    student_id: int
    institution_id: int
    current_status: str
    accepted_offer_id: Optional[int] = None
    current_highest_ctc: float
    current_tier_rank: int
    current_tier_name: Optional[str] = None
    active_applications_count: int
    total_offers_count: int
    debarred_until: Optional[datetime] = None
    debarment_reason: Optional[str] = None
    is_debarred: bool = False

    model_config = ConfigDict(from_attributes=True)


class StudentPlacementStatusUpdate(BaseModel):
    current_status: Optional[str] = Field(None, pattern="^(UNPLACED|PLACED|OPTED_OUT|DEBARRED)$")
    accepted_offer_id: Optional[int] = None
    current_highest_ctc: Optional[float] = Field(None, ge=0.0)
    current_tier_rank: Optional[int] = Field(None, ge=0)
    active_applications_count: Optional[int] = Field(None, ge=0)
    total_offers_count: Optional[int] = Field(None, ge=0)
    debarred_until: Optional[datetime] = None
    debarment_reason: Optional[str] = None


class PolicyComplianceCheckRequest(BaseModel):
    student_id: Optional[int] = None
    drive_id: int


class PolicyComplianceResult(BaseModel):
    is_policy_compliant: bool
    failing_reasons: List[str] = []
    current_student_status: str
    active_applications_count: int
    max_active_applications: int
    active_override_applied: bool = False
    details: Dict[str, Any] = {}


class PolicyImpactSimulationResponse(BaseModel):
    can_apply: bool
    policy_name: str
    compliance_reasons: List[str] = []
    current_status: str
    current_highest_ctc: float
    current_tier_name: Optional[str] = None
    target_drive_id: int
    target_drive_title: str
    target_ctc: float
    target_tier_name: str
    target_tier_rank: int
    current_active_applications: int
    max_active_applications: int
    projected_applications_if_applied: int
    projected_impact_on_offer: Dict[str, Any]


class PolicyOverrideCreate(BaseModel):
    student_id: int
    policy_id: Optional[int] = None
    override_type: str = Field(
        default="DREAM_UPGRADE_EXCEPTION",
        pattern="^(DREAM_UPGRADE_EXCEPTION|MAX_APPS_EXCEPTION|DEBARMENT_PARDON|GENERAL_POLICY_EXCEPTION)$",
    )
    justification: str = Field(..., min_length=5)


class PolicyOverrideResponse(BaseModel):
    id: int
    institution_id: int
    student_id: int
    policy_id: Optional[int] = None
    authorized_by_user_id: int
    override_type: str
    justification: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)