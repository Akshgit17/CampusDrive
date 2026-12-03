from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
from app.modules.applications.models import Application
from app.modules.auth.models import User, UserSession
from app.modules.audit.models import AuditLog
from app.modules.audit.service import record_audit_log
from app.modules.companies.models import Company
from app.modules.drives.models import JobPosition, PlacementDrive
from app.modules.institutions.models import (
    AcademicBatch,
    DegreeProgram,
    Department,
    FacultyDepartmentMapping,
    Institution,
)
from app.modules.offers.models import Offer
from app.modules.policies.models import PlacementPolicy, PolicyTierBand, StudentPlacementStatus
from app.modules.students.models import AcademicRecord, StudentDocument, StudentProfile


@pytest.fixture
async def setup_analytics_audit_env(db_session: AsyncSession):
    # 1. Institutions
    inst1 = Institution(
        name="Sahyadri Institute of Technology",
        code="SIT",
        subdomain="sit",
        status="ACTIVE",
        subscription_tier="ENTERPRISE",
        seat_limit=5000,
        primary_color="#2E5BFF",
    )
    inst2 = Institution(
        name="Malnad College of Engineering",
        code="MCE",
        subdomain="mce",
        status="ACTIVE",
        subscription_tier="STANDARD",
        seat_limit=2000,
        primary_color="#10B981",
    )
    db_session.add_all([inst1, inst2])
    await db_session.flush()

    # 2. Departments & Programs in Inst1
    dept_cse = Department(institution_id=inst1.id, name="Computer Science", code="CSE", is_active=True)
    dept_ece = Department(institution_id=inst1.id, name="Electronics & Communication", code="ECE", is_active=True)
    db_session.add_all([dept_cse, dept_ece])
    await db_session.flush()

    prog_cse = DegreeProgram(department_id=dept_cse.id, institution_id=inst1.id, name="B.Tech Computer Science", graduation_level="UNDERGRADUATE", duration_years=4)
    prog_ece = DegreeProgram(department_id=dept_ece.id, institution_id=inst1.id, name="B.Tech Electronics", graduation_level="UNDERGRADUATE", duration_years=4)
    db_session.add_all([prog_cse, prog_ece])
    await db_session.flush()

    batch_cse = AcademicBatch(institution_id=inst1.id, degree_program_id=prog_cse.id, graduation_year=2026, batch_name="B.Tech CSE 2026")
    batch_ece = AcademicBatch(institution_id=inst1.id, degree_program_id=prog_ece.id, graduation_year=2026, batch_name="B.Tech ECE 2026")
    db_session.add_all([batch_cse, batch_ece])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # 3. Users
    super_admin = User(
        email="superadmin@campusdrive.internal",
        password_hash=pwd_hash,
        full_name="Platform Super Admin",
        role=UserRole.SUPER_ADMIN,
        institution_id=None,
        is_active=True,
    )
    inst1_admin = User(
        email="admin@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT Administrator",
        role=UserRole.INSTITUTION_ADMIN,
        institution_id=inst1.id,
        is_active=True,
    )
    inst2_admin = User(
        email="admin@mce.edu.in",
        password_hash=pwd_hash,
        full_name="MCE Administrator",
        role=UserRole.INSTITUTION_ADMIN,
        institution_id=inst2.id,
        is_active=True,
    )
    tpo_user = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT Placement Officer",
        role=UserRole.PLACEMENT_OFFICER,
        institution_id=inst1.id,
        is_active=True,
    )
    coord_cse = User(
        email="coord.cse@sit.edu.in",
        password_hash=pwd_hash,
        full_name="CSE Department Coordinator",
        role=UserRole.FACULTY_COORDINATOR,
        institution_id=inst1.id,
        is_active=True,
    )
    stud1_user = User(
        email="rahul.cse@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Rahul Sharma",
        role=UserRole.STUDENT,
        institution_id=inst1.id,
        is_active=True,
    )
    stud2_user = User(
        email="ananya.cse@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Ananya Hegde",
        role=UserRole.STUDENT,
        institution_id=inst1.id,
        is_active=True,
    )
    stud3_user = User(
        email="vikram.ece@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Vikram Verma",
        role=UserRole.STUDENT,
        institution_id=inst1.id,
        is_active=True,
    )
    db_session.add_all([super_admin, inst1_admin, inst2_admin, tpo_user, coord_cse, stud1_user, stud2_user, stud3_user])
    await db_session.flush()

    # Faculty coordinator mapping to CSE
    coord_map = FacultyDepartmentMapping(
        institution_id=inst1.id,
        user_id=coord_cse.id,
        department_id=dept_cse.id,
        can_verify_academics=True,
    )
    db_session.add(coord_map)

    # 4. Student Profiles
    prof1_cse = StudentProfile(user_id=stud1_user.id, institution_id=inst1.id, department_id=dept_cse.id, batch_id=batch_cse.id, roll_number="2026CSE001", is_verified=True)
    prof2_cse = StudentProfile(user_id=stud2_user.id, institution_id=inst1.id, department_id=dept_cse.id, batch_id=batch_cse.id, roll_number="2026CSE002", is_verified=True)
    prof3_ece = StudentProfile(user_id=stud3_user.id, institution_id=inst1.id, department_id=dept_ece.id, batch_id=batch_ece.id, roll_number="2026ECE001", is_verified=True)
    db_session.add_all([prof1_cse, prof2_cse, prof3_ece])
    await db_session.flush()

    rec1 = AcademicRecord(student_id=prof1_cse.id, institution_id=inst1.id, tenth_percentage=92.0, twelfth_percentage=90.0, current_cgpa=8.8, active_backlogs=0, historical_backlogs=0)
    rec2 = AcademicRecord(student_id=prof2_cse.id, institution_id=inst1.id, tenth_percentage=95.0, twelfth_percentage=94.0, current_cgpa=9.4, active_backlogs=0, historical_backlogs=0)
    rec3 = AcademicRecord(student_id=prof3_ece.id, institution_id=inst1.id, tenth_percentage=85.0, twelfth_percentage=82.0, current_cgpa=7.9, active_backlogs=0, historical_backlogs=0)
    db_session.add_all([rec1, rec2, rec3])

    # 5. Company & Placement Drive
    company = Company(
        legal_name="Apex Global Technologies India Pvt Ltd",
        trade_name="Apex Tech",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200KA2020PTC134567",
        website="https://apextech.com",
        industry="Technology",
        global_status="VERIFIED",
    )
    db_session.add(company)
    await db_session.flush()

    drive = PlacementDrive(
        institution_id=inst1.id,
        company_id=company.id,
        title="Apex Campus Hiring 2026",
        drive_code="DRV-APEX-01",
        status="IN_PROGRESS",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_user.id,
    )
    db_session.add(drive)
    await db_session.flush()

    pos1 = JobPosition(
        drive_id=drive.id,
        role_title="Software Engineer",
        description="Core backend engineering role",
        base_salary=1000000.0,
        total_ctc=1200000.0,
        tier_classification="DREAM",
    )
    pos2 = JobPosition(
        drive_id=drive.id,
        role_title="Principal R&D Specialist",
        description="Advanced R&D engineering role",
        base_salary=2000000.0,
        total_ctc=2400000.0,
        tier_classification="SUPER_DREAM",
    )
    db_session.add_all([pos1, pos2])
    await db_session.flush()

    # Resumes
    doc1 = StudentDocument(student_id=prof1_cse.id, institution_id=inst1.id, document_type="RESUME", title="rahul_resume.pdf", file_path="uploads/sit/rahul_resume.pdf", file_size_bytes=1024, mime_type="application/pdf", is_default_resume=True)
    doc2 = StudentDocument(student_id=prof2_cse.id, institution_id=inst1.id, document_type="RESUME", title="ananya_resume.pdf", file_path="uploads/sit/ananya_resume.pdf", file_size_bytes=1024, mime_type="application/pdf", is_default_resume=True)
    doc3 = StudentDocument(student_id=prof3_ece.id, institution_id=inst1.id, document_type="RESUME", title="vikram_resume.pdf", file_path="uploads/sit/vikram_resume.pdf", file_size_bytes=1024, mime_type="application/pdf", is_default_resume=True)
    db_session.add_all([doc1, doc2, doc3])
    await db_session.flush()

    # Applications
    app1 = Application(drive_id=drive.id, student_id=prof1_cse.id, resume_document_id=doc1.id, status="OFFER_ACCEPTED")
    app2 = Application(drive_id=drive.id, student_id=prof2_cse.id, resume_document_id=doc2.id, status="OFFER_ACCEPTED")
    app3 = Application(drive_id=drive.id, student_id=prof3_ece.id, resume_document_id=doc3.id, status="APPLIED")
    db_session.add_all([app1, app2, app3])
    await db_session.flush()

    # Offers (12 LPA and 24 LPA accepted; 6 LPA issued)
    now_utc = datetime.now(timezone.utc)
    deadline = now_utc + timedelta(days=7)

    offer1 = Offer(
        drive_id=drive.id,
        job_position_id=pos1.id,
        student_id=prof1_cse.id,
        institution_id=inst1.id,
        total_ctc=1200000.0,
        offer_status="ACCEPTED",
        decision_deadline=deadline,
        student_decision_at=now_utc,
    )
    offer2 = Offer(
        drive_id=drive.id,
        job_position_id=pos2.id,
        student_id=prof2_cse.id,
        institution_id=inst1.id,
        total_ctc=2400000.0,
        offer_status="ACCEPTED",
        decision_deadline=deadline,
        student_decision_at=now_utc,
    )
    offer3 = Offer(
        drive_id=drive.id,
        job_position_id=pos1.id,
        student_id=prof3_ece.id,
        institution_id=inst1.id,
        total_ctc=600000.0,
        offer_status="ISSUED",
        decision_deadline=deadline,
    )
    db_session.add_all([offer1, offer2, offer3])
    await db_session.flush()

    # Placement Statuses
    st1 = StudentPlacementStatus(
        student_id=prof1_cse.id,
        institution_id=inst1.id,
        current_status="PLACED",
        accepted_offer_id=offer1.id,
        current_highest_ctc=1200000.0,
    )
    st2 = StudentPlacementStatus(
        student_id=prof2_cse.id,
        institution_id=inst1.id,
        current_status="PLACED",
        accepted_offer_id=offer2.id,
        current_highest_ctc=2400000.0,
    )
    st3 = StudentPlacementStatus(
        student_id=prof3_ece.id,
        institution_id=inst1.id,
        current_status="OPTED_OUT",
        debarment_reason="Pursuing Master of Science overseas",
    )
    db_session.add_all([st1, st2, st3])
    await db_session.commit()

    yield {
        "inst1": inst1,
        "inst2": inst2,
        "dept_cse": dept_cse,
        "dept_ece": dept_ece,
        "super_admin": super_admin,
        "inst1_admin": inst1_admin,
        "inst2_admin": inst2_admin,
        "tpo": tpo_user,
        "coord_cse": coord_cse,
        "stud1": stud1_user,
        "stud2": stud2_user,
        "stud3": stud3_user,
        "prof1_cse": prof1_cse,
        "prof2_cse": prof2_cse,
        "prof3_ece": prof3_ece,
        "company": company,
        "drive": drive,
        "offer1": offer1,
        "offer2": offer2,
    }

    # Teardown
    await db_session.execute(delete(AuditLog))
    await db_session.execute(delete(Offer))
    await db_session.execute(delete(StudentPlacementStatus))
    await db_session.execute(delete(Application))
    await db_session.execute(delete(StudentDocument))
    await db_session.execute(delete(JobPosition))
    await db_session.execute(delete(PlacementDrive))
    await db_session.execute(delete(Company))
    await db_session.execute(delete(AcademicRecord))
    await db_session.execute(delete(StudentProfile))
    await db_session.execute(delete(FacultyDepartmentMapping))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(UserSession))
    await db_session.execute(delete(User))
    await db_session.execute(delete(Institution))
    await db_session.commit()


async def _login(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass123!"},
    )
    assert res.status_code == 200
    return res.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_record_audit_log_and_query_filters(client: AsyncClient, db_session: AsyncSession, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    inst1 = env["inst1"]
    inst1_admin = env["inst1_admin"]
    tpo = env["tpo"]

    # 1. Record several audit events
    log1 = await record_audit_log(
        db_session,
        institution_id=inst1.id,
        actor_user_id=tpo.id,
        actor_role=UserRole.PLACEMENT_OFFICER.value,
        action="OFFER_ISSUED",
        resource_type="offer",
        resource_id="101",
        before_state={"status": "DRAFT"},
        after_state={"status": "ISSUED", "ctc": 1200000.0},
        reason="Candidate completed final recruitment round",
        ip_address="192.168.1.100",
        user_agent="Mozilla/5.0 TestSuite",
    )
    log2 = await record_audit_log(
        db_session,
        institution_id=inst1.id,
        actor_user_id=tpo.id,
        actor_role=UserRole.PLACEMENT_OFFICER.value,
        action="ELIGIBILITY_OVERRIDE",
        resource_type="eligibility_override",
        resource_id="202",
        before_state={"is_eligible": False},
        after_state={"is_eligible": True},
        reason="Approved medical exemption for backlogs",
        ip_address="192.168.1.100",
    )
    log3 = await record_audit_log(
        db_session,
        institution_id=inst1.id,
        actor_user_id=inst1_admin.id,
        actor_role=UserRole.INSTITUTION_ADMIN.value,
        action="STUDENT_ACADEMIC_LOCKED",
        resource_type="student_profile",
        resource_id="303",
        reason="Approved and verified graduation semester grades",
    )
    await db_session.commit()

    token = await _login(client, inst1_admin.email)
    headers = {"Authorization": f"Bearer {token}"}

    # 2. List all logs
    res = await client.get("/api/v1/audit-logs", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["total"] >= 3
    items = body["data"]["items"]
    assert any(i["action"] == "OFFER_ISSUED" for i in items)

    # 3. Filter by action
    res_filtered = await client.get("/api/v1/audit-logs?action=ELIGIBILITY_OVERRIDE", headers=headers)
    assert res_filtered.status_code == 200
    filtered_items = res_filtered.json()["data"]["items"]
    assert len(filtered_items) == 1
    assert filtered_items[0]["action"] == "ELIGIBILITY_OVERRIDE"
    assert filtered_items[0]["resource_id"] == "202"

    # 4. Filter by resource_type
    res_res = await client.get("/api/v1/audit-logs?resource_type=student_profile", headers=headers)
    assert res_res.status_code == 200
    assert res_res.json()["data"]["items"][0]["action"] == "STUDENT_ACADEMIC_LOCKED"

    # 5. Fetch single audit log by ID
    res_single = await client.get(f"/api/v1/audit-logs/{log1.id}", headers=headers)
    assert res_single.status_code == 200
    single_data = res_single.json()["data"]
    assert single_data["id"] == log1.id
    assert single_data["action"] == "OFFER_ISSUED"
    assert single_data["ip_address"] == "192.168.1.100"


@pytest.mark.asyncio
async def test_audit_log_tenant_isolation_and_super_admin_view(client: AsyncClient, db_session: AsyncSession, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    inst1 = env["inst1"]
    inst2 = env["inst2"]
    inst1_admin = env["inst1_admin"]
    inst2_admin = env["inst2_admin"]
    super_admin = env["super_admin"]

    # Record log for inst1 and inst2
    await record_audit_log(
        db_session,
        institution_id=inst1.id,
        action="INST1_EVENT",
        resource_type="system",
        resource_id="1",
    )
    log2 = await record_audit_log(
        db_session,
        institution_id=inst2.id,
        action="INST2_EVENT",
        resource_type="system",
        resource_id="2",
    )
    await db_session.commit()

    token1 = await _login(client, inst1_admin.email)
    token2 = await _login(client, inst2_admin.email)
    token_super = await _login(client, super_admin.email)

    # Inst1 admin cannot see Inst2 logs
    res1 = await client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {token1}"})
    assert res1.status_code == 200
    actions1 = [i["action"] for i in res1.json()["data"]["items"]]
    assert "INST1_EVENT" in actions1
    assert "INST2_EVENT" not in actions1

    # Inst1 admin fetching Inst2 log by ID directly is denied
    res_cross = await client.get(f"/api/v1/audit-logs/{log2.id}", headers={"Authorization": f"Bearer {token1}"})
    assert res_cross.status_code in {403, 404}

    # Super admin can see all logs and filter by institution
    res_super_all = await client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {token_super}"})
    assert res_super_all.status_code == 200
    actions_super = [i["action"] for i in res_super_all.json()["data"]["items"]]
    assert "INST1_EVENT" in actions_super
    assert "INST2_EVENT" in actions_super

    res_super_inst2 = await client.get(f"/api/v1/audit-logs?institution_id={inst2.id}", headers={"Authorization": f"Bearer {token_super}"})
    assert res_super_inst2.status_code == 200
    assert all(i["institution_id"] == inst2.id for i in res_super_inst2.json()["data"]["items"])


@pytest.mark.asyncio
async def test_audit_log_tamper_proof_immutability(db_session: AsyncSession, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    inst1 = env["inst1"]

    log = await record_audit_log(
        db_session,
        institution_id=inst1.id,
        action="ORIGINAL_IMMUTABLE_ACTION",
        resource_type="audit_trial",
        resource_id="999",
    )
    await db_session.commit()
    log_id = log.id

    # 1. Direct update must fail via SQLAlchemy event listener
    log.action = "TAMPERED_ACTION"
    with pytest.raises(ValueError, match="AuditLog entries are append-only and cannot be updated."):
        await db_session.flush()

    await db_session.rollback()

    # 2. Direct deletion must fail via SQLAlchemy event listener
    fresh_log = await db_session.get(AuditLog, log_id)
    assert fresh_log is not None
    with pytest.raises(ValueError, match="AuditLog entries are append-only and cannot be deleted."):
        await db_session.delete(fresh_log)
        await db_session.flush()

    await db_session.rollback()


@pytest.mark.asyncio
async def test_overview_analytics_metrics_and_ctc_calculations(client: AsyncClient, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    inst1_admin = env["inst1_admin"]

    token = await _login(client, inst1_admin.email)
    headers = {"Authorization": f"Bearer {token}"}

    res = await client.get("/api/v1/analytics/overview", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]

    # Student counts: 3 total, 2 placed, 1 opted out
    assert data["total_students"] == 3
    assert data["placed_students"] == 2
    assert data["opted_out_students"] == 1
    assert data["unplaced_students"] == 0
    # Placement rate = 2 placed / (3 total - 1 opted_out) = 100.0%
    assert data["placement_rate_percentage"] == 100.0

    # CTC calculations: 12 LPA and 24 LPA
    assert data["average_ctc"] == 1800000.0
    assert data["median_ctc"] == 1800000.0
    assert data["highest_ctc"] == 2400000.0
    assert data["lowest_ctc"] == 1200000.0

    # Department metrics: CSE has 2 placed / 2 total (100%), ECE has 0 placed / 1 total (0%)
    dept_metrics = {d["department_code"]: d for d in data["department_metrics"]}
    assert "CSE" in dept_metrics
    assert dept_metrics["CSE"]["total_students"] == 2
    assert dept_metrics["CSE"]["placed_students"] == 2
    assert dept_metrics["CSE"]["placement_rate_percentage"] == 100.0
    assert dept_metrics["CSE"]["average_ctc"] == 1800000.0

    assert "ECE" in dept_metrics
    assert dept_metrics["ECE"]["total_students"] == 1
    assert dept_metrics["ECE"]["placed_students"] == 0

    # Salary bands:
    bands = {b["band_name"]: b["placed_count"] for b in data["salary_bands"]}
    assert bands["10.0 - 15.0 LPA"] == 1  # 12 LPA
    assert bands["> 20.0 LPA"] == 1       # 24 LPA

    # Top companies
    top_comps = data["top_companies"]
    assert len(top_comps) >= 1
    assert top_comps[0]["company_name"] == "Apex Tech"
    assert top_comps[0]["offers_count"] == 2

    # Funnel
    funnel = data["recruitment_funnel"]
    assert funnel["total_applications"] == 3
    assert funnel["selected"] == 2
    assert funnel["offers_accepted"] == 2


@pytest.mark.asyncio
async def test_overview_analytics_department_scoping_for_faculty_coordinator(client: AsyncClient, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    coord_cse = env["coord_cse"]

    token = await _login(client, coord_cse.email)
    headers = {"Authorization": f"Bearer {token}"}

    res = await client.get("/api/v1/analytics/overview", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    # Scoped strictly to CSE department: total_students = 2, placed_students = 2
    assert data["total_students"] == 2
    assert data["placed_students"] == 2
    assert data["opted_out_students"] == 0
    assert data["placement_rate_percentage"] == 100.0


@pytest.mark.asyncio
async def test_naac_criterion_5_2_1_report_and_csv_export(client: AsyncClient, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    tpo = env["tpo"]

    token = await _login(client, tpo.email)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. JSON Report
    res = await client.get("/api/v1/analytics/naac", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "Criterion 5.2.1" in data["criterion"]
    assert data["institution_name"] == "Sahyadri Institute of Technology"
    assert data["total_graduating_students"] == 3
    assert data["total_placed_students"] == 2
    assert data["placement_percentage"] == 66.67
    assert len(data["records"]) == 2

    rec1 = data["records"][0]
    assert rec1["employer_name"] == "Apex Tech"
    assert rec1["pay_package_ctc"] in {1200000.0, 2400000.0}

    # 2. CSV Report via format=csv
    res_csv = await client.get("/api/v1/analytics/naac?format=csv", headers=headers)
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv.headers["content-type"]
    assert "attachment; filename=" in res_csv.headers["content-disposition"]
    csv_text = res_csv.text
    assert "Academic Year,Student Name,Roll Number" in csv_text
    assert "Apex Tech" in csv_text
    assert "1200000.00" in csv_text

    # 3. CSV Report via /export endpoint
    res_export = await client.get("/api/v1/analytics/naac/export", headers=headers)
    assert res_export.status_code == 200
    assert "text/csv" in res_export.headers["content-type"]


@pytest.mark.asyncio
async def test_nirf_higher_education_report_and_csv_export(client: AsyncClient, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    inst1_admin = env["inst1_admin"]

    token = await _login(client, inst1_admin.email)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. JSON Report
    res = await client.get("/api/v1/analytics/nirf", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "NIRF Higher Education" in data["metric"]
    assert len(data["programs"]) >= 1

    ug_prog = next(p for p in data["programs"] if "UG" in p["program_level"])
    assert ug_prog["total_students_graduated"] == 3
    assert ug_prog["students_placed"] == 2
    assert ug_prog["median_salary_inr"] == 1800000.0
    assert ug_prog["median_salary_lpa"] == 18.0
    assert ug_prog["students_selected_for_higher_studies"] == 1
    assert ug_prog["overall_placement_percentage"] == 66.67

    # 2. CSV Report via format=csv
    res_csv = await client.get("/api/v1/analytics/nirf?format=csv", headers=headers)
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv.headers["content-type"]
    csv_text = res_csv.text
    assert "Academic Year,Program Level,Graduating Students" in csv_text
    assert "UG [4 Years Program]" in csv_text
    assert "1800000.00" in csv_text


@pytest.mark.asyncio
async def test_analytics_and_audit_rbac_guards(client: AsyncClient, setup_analytics_audit_env: dict):
    env = setup_analytics_audit_env
    stud1 = env["stud1"]

    token = await _login(client, stud1.email)
    headers = {"Authorization": f"Bearer {token}"}

    # Student cannot access audit logs
    res_audit = await client.get("/api/v1/audit-logs", headers=headers)
    assert res_audit.status_code == 403

    # Student cannot access NAAC statutory report
    res_naac = await client.get("/api/v1/analytics/naac", headers=headers)
    assert res_naac.status_code == 403

    # Student cannot access NIRF statutory report
    res_nirf = await client.get("/api/v1/analytics/nirf", headers=headers)
    assert res_nirf.status_code == 403