from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class EligibilityRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    rule_ast: Dict[str, Any] = Field(description="Declarative AST rule tree")


class EligibilityRuleVersionResponse(BaseModel):
    id: int
    rule_id: int
    version_number: int
    rule_ast: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EligibilityRuleResponse(BaseModel):
    id: int
    drive_id: int
    name: str
    active_version_number: int
    active_rule_ast: Dict[str, Any]
    total_versions: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CriteriaBreakdownItem(BaseModel):
    field: str
    operator: str
    expected_value: Any
    actual_value: Any
    is_satisfied: bool
    explanation: str


class StudentEligibilityResponse(BaseModel):
    drive_id: int
    student_id: int
    is_eligible: bool
    is_overridden: bool = False
    override_reason: Optional[str] = None
    failing_reasons: List[str] = []
    criteria_breakdown: List[CriteriaBreakdownItem] = []
    rule_version_number: Optional[int] = None


class EligibilitySimulationRequest(BaseModel):
    rule_ast: Optional[Dict[str, Any]] = None


class DepartmentSimulationStats(BaseModel):
    department_id: int
    department_code: str
    total_students: int
    eligible_count: int
    ineligible_count: int
    eligibility_rate_percent: float


class EligibilitySimulationResponse(BaseModel):
    drive_id: int
    total_candidates_evaluated: int
    total_eligible: int
    total_ineligible: int
    overall_eligibility_rate_percent: float
    department_breakdown: List[DepartmentSimulationStats] = []


class EligibilityOverrideCreate(BaseModel):
    student_id: int
    is_override_eligible: bool = Field(default=True)
    reason: str = Field(min_length=5, max_length=500)


class EligibilityOverrideResponse(BaseModel):
    id: int
    drive_id: int
    student_id: int
    is_override_eligible: bool
    reason: str
    granted_by_user_id: int
    granted_at: datetime

    model_config = ConfigDict(from_attributes=True)