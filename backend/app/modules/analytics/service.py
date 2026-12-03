import csv
import io
from typing import Dict, List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException
from app.modules.applications.models import Application
from app.modules.companies.models import Company
from app.modules.drives.models import PlacementDrive
from app.modules.institutions.models import AcademicBatch, DegreeProgram, Department, Institution
from app.modules.offers.models import Offer
from app.modules.policies.models import StudentPlacementStatus
from app.modules.students.models import StudentProfile
from app.modules.analytics.schemas import (
    DepartmentMetric,
    NAACPlacementRecord,
    NAACReportResponse,
    NIRFProgramMetric,
    NIRFReportResponse,
    OverviewAnalyticsResponse,
    RecruitmentFunnelMetric,
    SalaryBandMetric,
    TopCompanyMetric,
)


def calculate_median(values: List[float]) -> float:
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    count = len(sorted_vals)
    if count % 2 == 1:
        return round(sorted_vals[count // 2], 2)
    return round((sorted_vals[count // 2 - 1] + sorted_vals[count // 2]) / 2.0, 2)


async def get_overview_analytics(
    db: AsyncSession,
    institution_id: int,
    *,
    academic_year: Optional[str] = None,
    batch_id: Optional[int] = None,
    department_id: Optional[int] = None,
) -> OverviewAnalyticsResponse:
    # 1. Fetch scoped student cohort
    student_query = (
        select(StudentProfile)
        .options(
            selectinload(StudentProfile.department),
            selectinload(StudentProfile.batch),
        )
        .where(StudentProfile.institution_id == institution_id)
    )
    if department_id:
        student_query = student_query.where(StudentProfile.department_id == department_id)
    if batch_id:
        student_query = student_query.where(StudentProfile.batch_id == batch_id)
    if academic_year:
        student_query = student_query.join(AcademicBatch).where(
            func.cast(AcademicBatch.graduation_year, func.TEXT).like(f"%{academic_year[-4:]}%")
        )

    student_res = await db.execute(student_query)
    students = student_res.scalars().all()
    total_students = len(students)
    student_ids = [s.id for s in students]

    # 2. Placement statuses and opted-out counts
    status_query = select(StudentPlacementStatus).where(
        StudentPlacementStatus.institution_id == institution_id
    )
    if student_ids:
        status_query = status_query.where(StudentPlacementStatus.student_id.in_(student_ids))
    elif total_students == 0:
        status_query = status_query.where(func.false())

    status_res = await db.execute(status_query)
    statuses = status_res.scalars().all()
    status_map = {s.student_id: s for s in statuses}
    opted_out_count = sum(1 for s in statuses if s.current_status == "OPTED_OUT")

    # 3. Accepted offers for CTC analytics
    offer_query = (
        select(Offer)
        .options(
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.documents),
        )
        .where(
            Offer.institution_id == institution_id,
            Offer.offer_status == "ACCEPTED",
        )
    )
    if student_ids:
        offer_query = offer_query.where(Offer.student_id.in_(student_ids))
    elif total_students == 0:
        offer_query = offer_query.where(func.false())

    offer_res = await db.execute(offer_query)
    accepted_offers = offer_res.scalars().all()

    # Total offers issued (all non-draft offers)
    issued_query = select(func.count(Offer.id)).where(
        Offer.institution_id == institution_id,
        Offer.offer_status != "DRAFT",
    )
    if student_ids:
        issued_query = issued_query.where(Offer.student_id.in_(student_ids))
    elif total_students == 0:
        issued_query = issued_query.where(func.false())

    issued_res = await db.execute(issued_query)
    total_offers_issued = issued_res.scalar() or 0

    # 4. Determine placed students count
    placed_student_ids = {o.student_id for o in accepted_offers}
    for st in statuses:
        if st.current_status == "PLACED":
            placed_student_ids.add(st.student_id)

    placed_count = len(placed_student_ids)
    unplaced_count = max(0, total_students - placed_count - opted_out_count)
    effective_eligible = total_students - opted_out_count
    placement_rate = (
        round((placed_count / effective_eligible) * 100.0, 2)
        if effective_eligible > 0
        else (round((placed_count / total_students) * 100.0, 2) if total_students > 0 else 0.0)
    )

    # 5. Salary & CTC statistics
    ctcs = [float(o.total_ctc) for o in accepted_offers]
    avg_ctc = round(sum(ctcs) / len(ctcs), 2) if ctcs else 0.0
    med_ctc = calculate_median(ctcs)
    max_ctc = round(max(ctcs), 2) if ctcs else 0.0
    min_ctc = round(min(ctcs), 2) if ctcs else 0.0

    # 6. Department breakdown
    dept_query = select(Department).where(Department.institution_id == institution_id)
    if department_id:
        dept_query = dept_query.where(Department.id == department_id)
    dept_res = await db.execute(dept_query)
    departments = dept_res.scalars().all()

    department_metrics: List[DepartmentMetric] = []
    for dept in departments:
        dept_students = [s for s in students if s.department_id == dept.id]
        dept_total = len(dept_students)
        dept_placed = sum(1 for s in dept_students if s.id in placed_student_ids)
        dept_ctcs = [
            float(o.total_ctc)
            for o in accepted_offers
            if o.student and o.student.department_id == dept.id
        ]
        dept_rate = round((dept_placed / dept_total) * 100.0, 2) if dept_total > 0 else 0.0
        dept_avg = round(sum(dept_ctcs) / len(dept_ctcs), 2) if dept_ctcs else 0.0
        dept_max = round(max(dept_ctcs), 2) if dept_ctcs else 0.0

        department_metrics.append(
            DepartmentMetric(
                department_id=dept.id,
                department_name=dept.name,
                department_code=dept.code,
                total_students=dept_total,
                placed_students=dept_placed,
                placement_rate_percentage=dept_rate,
                average_ctc=dept_avg,
                highest_ctc=dept_max,
            )
        )

    # 7. Salary bands distribution
    bands_def = [
        ("< 5.0 LPA", 0.0, 500000.0),
        ("5.0 - 10.0 LPA", 500000.0, 1000000.0),
        ("10.0 - 15.0 LPA", 1000000.0, 1500000.0),
        ("15.0 - 20.0 LPA", 1500000.0, 2000000.0),
        ("> 20.0 LPA", 2000000.0, None),
    ]
    salary_bands: List[SalaryBandMetric] = []
    total_ctc_count = len(ctcs)
    for band_name, b_min, b_max in bands_def:
        if b_max is not None:
            count = sum(1 for c in ctcs if b_min <= c < b_max)
        else:
            count = sum(1 for c in ctcs if c >= b_min)
        pct = round((count / total_ctc_count) * 100.0, 2) if total_ctc_count > 0 else 0.0
        salary_bands.append(
            SalaryBandMetric(
                band_name=band_name,
                min_ctc=b_min,
                max_ctc=b_max,
                placed_count=count,
                percentage=pct,
            )
        )

    # 8. Top Recruiting Companies
    company_groups: Dict[int, Dict[str, Any]] = {}
    for o in accepted_offers:
        comp = o.drive.company if o.drive else None
        if not comp:
            continue
        c_id = comp.id
        c_name = comp.trade_name or comp.legal_name
        if c_id not in company_groups:
            company_groups[c_id] = {
                "id": c_id,
                "name": c_name,
                "ctcs": [],
            }
        company_groups[c_id]["ctcs"].append(float(o.total_ctc))

    top_companies: List[TopCompanyMetric] = []
    for c_id, info in sorted(company_groups.items(), key=lambda x: len(x[1]["ctcs"]), reverse=True)[:10]:
        c_ctcs = info["ctcs"]
        top_companies.append(
            TopCompanyMetric(
                company_id=c_id,
                company_name=info["name"],
                offers_count=len(c_ctcs),
                average_ctc=round(sum(c_ctcs) / len(c_ctcs), 2),
                highest_ctc=round(max(c_ctcs), 2),
            )
        )

    # 9. Recruitment Funnel
    app_query = select(Application).join(PlacementDrive).where(
        PlacementDrive.institution_id == institution_id
    )
    if student_ids:
        app_query = app_query.where(Application.student_id.in_(student_ids))
    elif total_students == 0:
        app_query = app_query.where(func.false())

    app_res = await db.execute(app_query)
    applications = app_res.scalars().all()

    total_apps = len(applications)
    shortlisted = sum(
        1
        for a in applications
        if a.status in {
            "SHORTLISTED",
            "IN_ASSESSMENT",
            "IN_INTERVIEW",
            "SELECTED",
            "OFFER_ISSUED",
            "OFFER_ACCEPTED",
        }
    )
    in_assessments = sum(
        1
        for a in applications
        if a.status in {
            "IN_ASSESSMENT",
            "IN_INTERVIEW",
            "SELECTED",
            "OFFER_ISSUED",
            "OFFER_ACCEPTED",
        }
    )
    in_interviews = sum(
        1
        for a in applications
        if a.status in {
            "IN_INTERVIEW",
            "SELECTED",
            "OFFER_ISSUED",
            "OFFER_ACCEPTED",
        }
    )
    selected = sum(
        1
        for a in applications
        if a.status in {"SELECTED", "OFFER_ISSUED", "OFFER_ACCEPTED"}
    )

    funnel = RecruitmentFunnelMetric(
        total_applications=total_apps,
        shortlisted=shortlisted,
        in_assessments=in_assessments,
        in_interviews=in_interviews,
        selected=selected,
        offers_issued=total_offers_issued,
        offers_accepted=len(accepted_offers),
    )

    return OverviewAnalyticsResponse(
        academic_year=academic_year,
        batch_id=batch_id,
        department_id=department_id,
        total_students=total_students,
        placed_students=placed_count,
        unplaced_students=unplaced_count,
        opted_out_students=opted_out_count,
        placement_rate_percentage=placement_rate,
        total_offers_issued=total_offers_issued,
        total_offers_accepted=len(accepted_offers),
        average_ctc=avg_ctc,
        median_ctc=med_ctc,
        highest_ctc=max_ctc,
        lowest_ctc=min_ctc,
        department_metrics=department_metrics,
        salary_bands=salary_bands,
        top_companies=top_companies,
        recruitment_funnel=funnel,
    )


async def get_naac_report(
    db: AsyncSession,
    institution_id: int,
    *,
    academic_year: Optional[str] = None,
    graduation_year: Optional[int] = None,
    department_id: Optional[int] = None,
) -> NAACReportResponse:
    inst_res = await db.execute(select(Institution).where(Institution.id == institution_id))
    institution = inst_res.scalar_one_or_none()
    if not institution:
        raise NotFoundException("Institution not found.")

    student_query = (
        select(StudentProfile)
        .options(
            selectinload(StudentProfile.user),
            selectinload(StudentProfile.department),
            selectinload(StudentProfile.batch).selectinload(AcademicBatch.degree_program),
        )
        .where(StudentProfile.institution_id == institution_id)
    )
    if department_id:
        student_query = student_query.where(StudentProfile.department_id == department_id)
    if graduation_year:
        student_query = student_query.join(AcademicBatch).where(
            AcademicBatch.graduation_year == graduation_year
        )

    student_res = await db.execute(student_query)
    students = student_res.scalars().all()
    student_map = {s.id: s for s in students}
    student_ids = list(student_map.keys())

    offer_query = (
        select(Offer)
        .options(
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.student).selectinload(StudentProfile.batch).selectinload(AcademicBatch.degree_program),
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.documents),
        )
        .where(
            Offer.institution_id == institution_id,
            Offer.offer_status == "ACCEPTED",
        )
    )
    if student_ids:
        offer_query = offer_query.where(Offer.student_id.in_(student_ids))
    elif len(students) == 0 and (department_id or graduation_year):
        offer_query = offer_query.where(func.false())

    offer_res = await db.execute(offer_query)
    accepted_offers = offer_res.scalars().all()

    records: List[NAACPlacementRecord] = []
    seen_students = set()
    for o in accepted_offers:
        st = o.student
        if not st or st.id in seen_students:
            continue
        seen_students.add(st.id)

        user_name = st.user.full_name if st.user else "Candidate"
        roll_no = st.roll_number
        prog_name = (
            st.batch.degree_program.name
            if (st.batch and st.batch.degree_program)
            else "Engineering"
        )
        dept_name = st.department.name if st.department else "General"
        comp_name = (
            (o.drive.company.trade_name or o.drive.company.legal_name)
            if o.drive and o.drive.company
            else "Corporate Recruiter"
        )
        ctc_val = float(o.total_ctc)
        lpa_val = round(ctc_val / 100000.0, 2)
        year_str = (
            academic_year
            or (str(st.batch.graduation_year) if (st.batch and st.batch.graduation_year) else "2025-26")
        )
        
        doc_ref = f"OFFER-REF-{o.id}"
        if o.documents:
            doc_ref = f"DOC-{o.documents[0].id}"

        placement_date = (
            o.student_decision_at.strftime("%Y-%m-%d")
            if o.student_decision_at
            else o.updated_at.strftime("%Y-%m-%d")
        )

        records.append(
            NAACPlacementRecord(
                academic_year=year_str,
                student_name=user_name,
                roll_number=roll_no,
                program_name=prog_name,
                department_name=dept_name,
                employer_name=comp_name,
                pay_package_ctc=ctc_val,
                pay_package_lpa=lpa_val,
                offer_letter_reference=doc_ref,
                placement_date=placement_date,
            )
        )

    total_graduating = len(students)
    total_placed = len(records)
    placement_pct = (
        round((total_placed / total_graduating) * 100.0, 2)
        if total_graduating > 0
        else 0.0
    )

    return NAACReportResponse(
        institution_name=institution.name,
        academic_year=academic_year or "2025-26",
        criterion="Criterion 5.2.1: Placement of outgoing students",
        total_graduating_students=total_graduating,
        total_placed_students=total_placed,
        placement_percentage=placement_pct,
        records=records,
    )


def export_naac_csv(report: NAACReportResponse) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Academic Year",
        "Student Name",
        "Roll Number",
        "Degree Program",
        "Department",
        "Employer Name",
        "Pay Package (INR)",
        "Pay Package (LPA)",
        "Offer Reference",
        "Placement Date",
    ])
    for r in report.records:
        writer.writerow([
            r.academic_year,
            r.student_name,
            r.roll_number,
            r.program_name,
            r.department_name,
            r.employer_name,
            f"{r.pay_package_ctc:.2f}",
            f"{r.pay_package_lpa:.2f}",
            r.offer_letter_reference or "",
            r.placement_date or "",
        ])
    return output.getvalue()


async def get_nirf_report(
    db: AsyncSession,
    institution_id: int,
    *,
    academic_year: Optional[str] = None,
    program_level: Optional[str] = None,
) -> NIRFReportResponse:
    inst_res = await db.execute(select(Institution).where(Institution.id == institution_id))
    institution = inst_res.scalar_one_or_none()
    if not institution:
        raise NotFoundException("Institution not found.")

    deg_query = (
        select(DegreeProgram)
        .options(selectinload(DegreeProgram.batches))
        .where(DegreeProgram.institution_id == institution_id)
    )
    if program_level:
        deg_query = deg_query.where(DegreeProgram.graduation_level == program_level)

    deg_res = await db.execute(deg_query)
    programs = deg_res.scalars().all()

    # Aggregate by graduation level (e.g., UNDERGRADUATE, POSTGRADUATE)
    level_groups: Dict[str, Dict[str, Any]] = {}

    for prog in programs:
        level = prog.graduation_level
        display_label = (
            f"UG [{prog.duration_years} Years Program]"
            if level == "UNDERGRADUATE"
            else f"PG [{prog.duration_years} Years Program]"
        )
        if display_label not in level_groups:
            level_groups[display_label] = {
                "program_level": display_label,
                "degree_ids": [],
            }
        level_groups[display_label]["degree_ids"].append(prog.id)

    program_metrics: List[NIRFProgramMetric] = []
    year_label = academic_year or "2025-26"

    for display_label, group in level_groups.items():
        degree_ids = group["degree_ids"]

        # Students in these programs
        st_query = (
            select(StudentProfile)
            .join(AcademicBatch, StudentProfile.batch_id == AcademicBatch.id)
            .where(
                StudentProfile.institution_id == institution_id,
                AcademicBatch.degree_program_id.in_(degree_ids),
            )
        )
        st_res = await db.execute(st_query)
        group_students = st_res.scalars().all()
        group_student_ids = [s.id for s in group_students]
        graduating_count = len(group_students)

        # Higher studies (OPTED_OUT)
        higher_studies_count = 0
        if group_student_ids:
            hs_query = select(func.count(StudentPlacementStatus.id)).where(
                StudentPlacementStatus.student_id.in_(group_student_ids),
                StudentPlacementStatus.current_status == "OPTED_OUT",
            )
            hs_res = await db.execute(hs_query)
            higher_studies_count = hs_res.scalar() or 0

        # Placed offers
        placed_ctcs: List[float] = []
        unique_placed_ids = set()
        if group_student_ids:
            off_query = select(Offer).where(
                Offer.institution_id == institution_id,
                Offer.offer_status == "ACCEPTED",
                Offer.student_id.in_(group_student_ids),
            )
            off_res = await db.execute(off_query)
            offers = off_res.scalars().all()
            for o in offers:
                if o.student_id not in unique_placed_ids:
                    unique_placed_ids.add(o.student_id)
                    placed_ctcs.append(float(o.total_ctc))

        placed_count = len(unique_placed_ids)
        median_inr = calculate_median(placed_ctcs)
        median_lpa = round(median_inr / 100000.0, 2)
        pct = (
            round((placed_count / graduating_count) * 100.0, 2)
            if graduating_count > 0
            else 0.0
        )

        program_metrics.append(
            NIRFProgramMetric(
                program_level=display_label,
                academic_year=year_label,
                total_students_graduated=graduating_count,
                students_placed=placed_count,
                median_salary_inr=median_inr,
                median_salary_lpa=median_lpa,
                students_selected_for_higher_studies=higher_studies_count,
                overall_placement_percentage=pct,
            )
        )

    return NIRFReportResponse(
        institution_name=institution.name,
        academic_year=year_label,
        metric="NIRF Higher Education Placement & Higher Studies Report",
        programs=program_metrics,
    )


def export_nirf_csv(report: NIRFReportResponse) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Academic Year",
        "Program Level",
        "Graduating Students",
        "Placed Students",
        "Median Salary (INR)",
        "Median Salary (LPA)",
        "Higher Studies Count",
        "Placement Percentage (%)",
    ])
    for p in report.programs:
        writer.writerow([
            p.academic_year,
            p.program_level,
            p.total_students_graduated,
            p.students_placed,
            f"{p.median_salary_inr:.2f}",
            f"{p.median_salary_lpa:.2f}",
            p.students_selected_for_higher_studies,
            f"{p.overall_placement_percentage:.2f}",
        ])
    return output.getvalue()