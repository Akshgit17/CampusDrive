from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class DepartmentMetric(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    department_id: int
    department_name: str
    department_code: str
    total_students: int
    placed_students: int
    placement_rate_percentage: float
    average_ctc: float
    highest_ctc: float


class SalaryBandMetric(BaseModel):
    band_name: str
    min_ctc: float
    max_ctc: Optional[float] = None
    placed_count: int
    percentage: float


class TopCompanyMetric(BaseModel):
    company_id: int
    company_name: str
    offers_count: int
    average_ctc: float
    highest_ctc: float


class RecruitmentFunnelMetric(BaseModel):
    total_applications: int
    shortlisted: int
    in_assessments: int
    in_interviews: int
    selected: int
    offers_issued: int
    offers_accepted: int


class OverviewAnalyticsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    academic_year: Optional[str] = None
    batch_id: Optional[int] = None
    department_id: Optional[int] = None
    total_students: int
    placed_students: int
    unplaced_students: int
    opted_out_students: int
    placement_rate_percentage: float
    total_offers_issued: int
    total_offers_accepted: int
    average_ctc: float
    median_ctc: float
    highest_ctc: float
    lowest_ctc: float
    department_metrics: List[DepartmentMetric]
    salary_bands: List[SalaryBandMetric]
    top_companies: List[TopCompanyMetric]
    recruitment_funnel: RecruitmentFunnelMetric


class NAACPlacementRecord(BaseModel):
    academic_year: str
    student_name: str
    roll_number: str
    program_name: str
    department_name: str
    employer_name: str
    pay_package_ctc: float
    pay_package_lpa: float
    offer_letter_reference: Optional[str] = None
    placement_date: Optional[str] = None


class NAACReportResponse(BaseModel):
    institution_name: str
    academic_year: str
    criterion: str = "Criterion 5.2.1: Placement of outgoing students"
    total_graduating_students: int
    total_placed_students: int
    placement_percentage: float
    records: List[NAACPlacementRecord]


class NIRFProgramMetric(BaseModel):
    program_level: str
    academic_year: str
    total_students_graduated: int
    students_placed: int
    median_salary_inr: float
    median_salary_lpa: float
    students_selected_for_higher_studies: int
    overall_placement_percentage: float


class NIRFReportResponse(BaseModel):
    institution_name: str
    academic_year: str
    metric: str = "NIRF Higher Education Placement & Higher Studies Report"
    programs: List[NIRFProgramMetric]