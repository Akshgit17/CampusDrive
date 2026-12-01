from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
from app.modules.applications.models import Application, ApplicationStageHistory
from app.modules.auth.models import User, UserSession
from app.modules.companies.models import (
    CandidateDataAccessLog,
    Company,
    CompanyMembership,
    InstitutionCompanyRelationship,
)
from app.modules.drives.models import DriveEligibleBatch, DriveRecruiter, JobPosition, PlacementDrive
from app.modules.eligibility.models import (
    EligibilityEvaluation,
    EligibilityEvaluationCriteriaResult,
    EligibilityOverride,
    EligibilityRule,
    EligibilityRuleVersion,
)
from app.modules.institutions.models import (
    AcademicBatch,
    DegreeProgram,
    Department,
    Institution,
    InstitutionSettings,
)
from app.modules.policies.models import (
    PlacementPolicy,
    PolicyOverride,
    PolicyTierBand,
    StudentPlacementStatus,
)
from app.modules.students.models import AcademicRecord, StudentDocument, StudentProfile


@pytest.fixture
async def setup_applications_test_environment(db_session: AsyncSession):
    # 1. Institution
    inst = Institution(
        name="Sahyadri Institute of Technology",
        code="SIT",
        subdomain="sit",
        status="ACTIVE",
        subscription_tier="ENTERPRISE",
        seat_limit=5000,
        primary_color="#2E5BFF",
    )
    db_session.add(inst)
    await db_session.flush()

    dept = Department(institution_id=inst.id, name="Computer Science", code="CSE", is_active=True)
    db_session.add(dept)
    await db_session.flush()

    prog = DegreeProgram(department_id=dept.id, institution_id=inst.id, name="B.Tech CSE")
    db_session.add(prog)
    await db_session.flush()

    batch_2026 = AcademicBatch(
        institution_id=inst.id,
        degree_program_id=prog.id,
        graduation_year=2026,
        batch_name="B.Tech CSE 2026",
    )
    batch_2025 = AcademicBatch(
        institution_id=inst.id,
        degree_program_id=prog.id,
        graduation_year=2025,
        batch_name="B.Tech CSE 2025",
    )
    db_session.add_all([batch_2026, batch_2025])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # Users
    tpo_user = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT TPO",
        role=UserRole.PLACEMENT_OFFICER,
        institution_id=inst.id,
        is_active=True,
    )
    stud1_user = User(
        email="rahul.cse@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Rahul Sharma",
        role=UserRole.STUDENT,
        institution_id=inst.id,
        is_active=True,
    )
    stud2_user = User(
        email="priya.cse@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Priya Patel",
        role=UserRole.STUDENT,
        institution_id=inst.id,
        is_active=True,
    )
    recruiter_assigned = User(
        email="recruiter.john@apexcorp.com",
        password_hash=pwd_hash,
        full_name="John Recruiter",
        role=UserRole.RECRUITER,
        institution_id=inst.id,
        is_active=True,
    )
    recruiter_unassigned = User(
        email="recruiter.alice@apexcorp.com",
        password_hash=pwd_hash,
        full_name="Alice Recruiter",
        role=UserRole.RECRUITER,
        institution_id=inst.id,
        is_active=True,
    )
    db_session.add_all([tpo_user, stud1_user, stud2_user, recruiter_assigned, recruiter_unassigned])
    await db_session.flush()

    # Profiles & Academic Records
    # Student 1: Eligible (CGPA 8.5)
    stud1_prof = StudentProfile(
        user_id=stud1_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch_2026.id,
        roll_number="SIT26CS001",
        gender="MALE",
        date_of_birth=date(2004, 5, 12),
        is_verified=True,
        verification_status="VERIFIED",
    )
    # Student 2: Ineligible (CGPA 6.2, below 7.5 cutoff)
    stud2_prof = StudentProfile(
        user_id=stud2_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch_2026.id,
        roll_number="SIT26CS002",
        gender="FEMALE",
        date_of_birth=date(2004, 8, 22),
        is_verified=True,
        verification_status="VERIFIED",
    )
    db_session.add_all([stud1_prof, stud2_prof])
    await db_session.flush()

    acad1 = AcademicRecord(
        student_id=stud1_prof.id,
        institution_id=inst.id,
        current_cgpa=8.50,
        tenth_percentage=88.0,
        twelfth_percentage=85.0,
        active_backlogs=0,
        historical_backlogs=0,
    )
    acad2 = AcademicRecord(
        student_id=stud2_prof.id,
        institution_id=inst.id,
        current_cgpa=6.20,
        tenth_percentage=72.0,
        twelfth_percentage=68.0,
        active_backlogs=1,
        historical_backlogs=2,
    )
    db_session.add_all([acad1, acad2])
    await db_session.flush()

    # Student Resumes
    doc1 = StudentDocument(
        student_id=stud1_prof.id,
        institution_id=inst.id,
        document_type="RESUME",
        title="Rahul_Sharma_SDE_Resume.pdf",
        file_path="uploads/resumes/sit/rahul_resume.pdf",
        file_size_bytes=102400,
        mime_type="application/pdf",
        is_default_resume=True,
    )
    doc2 = StudentDocument(
        student_id=stud2_prof.id,
        institution_id=inst.id,
        document_type="RESUME",
        title="Priya_Patel_Resume.pdf",
        file_path="uploads/resumes/sit/priya_resume.pdf",
        file_size_bytes=102400,
        mime_type="application/pdf",
        is_default_resume=True,
    )
    db_session.add_all([doc1, doc2])
    await db_session.flush()

    # Company & Memberships
    company = Company(
        legal_name="Apex Global Technologies",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200KA2021PTC111222",
        website="https://apexglobal.tech",
        industry="Technology",
        global_status="VERIFIED",
    )
    db_session.add(company)
    await db_session.flush()

    mem1 = CompanyMembership(company_id=company.id, user_id=recruiter_assigned.id, company_role="RECRUITER_MEMBER", is_active=True)
    mem2 = CompanyMembership(company_id=company.id, user_id=recruiter_unassigned.id, company_role="RECRUITER_MEMBER", is_active=True)
    rel = InstitutionCompanyRelationship(institution_id=inst.id, company_id=company.id, partnership_status="APPROVED", approved_by_user_id=tpo_user.id)
    db_session.add_all([mem1, mem2, rel])
    await db_session.flush()

    # Drives
    # Drive 1: Open, Published, Deadline in 14 days
    drive_open = PlacementDrive(
        institution_id=inst.id,
        company_id=company.id,
        title="Software Engineer Campus 2026",
        drive_code="DRV-APP-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_user.id,
    )
    # Drive 2: Closed
    drive_closed = PlacementDrive(
        institution_id=inst.id,
        company_id=company.id,
        title="Cloud Architect 2026",
        drive_code="DRV-APP-02",
        status="REGISTRATION_CLOSED",
        employment_type="FULL_TIME",
        job_locations=["Hyderabad"],
        application_deadline=datetime.now(timezone.utc) - timedelta(days=1),
        created_by_user_id=tpo_user.id,
    )
    db_session.add_all([drive_open, drive_closed])
    await db_session.flush()

    pos1 = JobPosition(drive_id=drive_open.id, role_title="SDE-1", description="Backend systems", total_ctc=1000000.0)
    pos2 = JobPosition(drive_id=drive_closed.id, role_title="Cloud Engineer", description="Cloud ops", total_ctc=1200000.0)
    db_session.add_all([pos1, pos2])

    b_map = DriveEligibleBatch(drive_id=drive_open.id, batch_id=batch_2026.id)
    rec_map = DriveRecruiter(drive_id=drive_open.id, recruiter_user_id=recruiter_assigned.id)
    db_session.add_all([b_map, rec_map])
    await db_session.flush()

    # Eligibility Rule: CGPA >= 7.50
    rule = EligibilityRule(drive_id=drive_open.id, institution_id=inst.id, name="Minimum 7.5 CGPA", active_version_number=1)
    db_session.add(rule)
    await db_session.flush()

    rule_ver = EligibilityRuleVersion(
        rule_id=rule.id,
        version_number=1,
        rule_ast={"type": "AND", "conditions": [{"field": "current_cgpa", "operator": "gte", "value": 7.50}]},
        created_by_user_id=tpo_user.id,
    )
    db_session.add(rule_ver)

    # Institutional Policy
    policy = PlacementPolicy(
        institution_id=inst.id,
        name="SIT Standard Placement Policy",
        one_offer_rule=True,
        max_offers_allowed=1,
        max_active_applications=5,
        allow_dream_upgrade=True,
        dream_upgrade_multiplier=1.50,
        enforce_debarment=True,
        is_active=True,
    )
    db_session.add(policy)
    await db_session.flush()

    bands = [
        PolicyTierBand(policy_id=policy.id, tier_name="Tier 3 - Regular", min_ctc=0.0, max_ctc=600000.0, order_rank=1),
        PolicyTierBand(policy_id=policy.id, tier_name="Tier 2 - Dream", min_ctc=600000.0, max_ctc=1200000.0, order_rank=2),
        PolicyTierBand(policy_id=policy.id, tier_name="Tier 1 - Super Dream", min_ctc=1200000.0, max_ctc=None, order_rank=3),
    ]
    db_session.add_all(bands)
    await db_session.commit()

    yield {
        "inst": inst,
        "tpo": tpo_user,
        "stud1": stud1_prof,
        "stud1_user": stud1_user,
        "stud2": stud2_prof,
        "stud2_user": stud2_user,
        "doc1": doc1,
        "doc2": doc2,
        "drive_open": drive_open,
        "drive_closed": drive_closed,
        "recruiter_assigned": recruiter_assigned,
        "recruiter_unassigned": recruiter_unassigned,
    }

    # Teardown
    await db_session.execute(delete(CandidateDataAccessLog))
    await db_session.execute(delete(ApplicationStageHistory))
    await db_session.execute(delete(Application))
    await db_session.execute(delete(PolicyOverride))
    await db_session.execute(delete(StudentPlacementStatus))
    await db_session.execute(delete(PolicyTierBand))
    await db_session.execute(delete(PlacementPolicy))
    await db_session.execute(delete(EligibilityEvaluationCriteriaResult))
    await db_session.execute(delete(EligibilityEvaluation))
    await db_session.execute(delete(EligibilityRuleVersion))
    await db_session.execute(delete(EligibilityRule))
    await db_session.execute(delete(DriveRecruiter))
    await db_session.execute(delete(DriveEligibleBatch))
    await db_session.execute(delete(JobPosition))
    await db_session.execute(delete(PlacementDrive))
    await db_session.execute(delete(InstitutionCompanyRelationship))
    await db_session.execute(delete(CompanyMembership))
    await db_session.execute(delete(Company))
    await db_session.execute(delete(StudentDocument))
    await db_session.execute(delete(AcademicRecord))
    await db_session.execute(delete(StudentProfile))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(UserSession))
    await db_session.execute(delete(User))
    await db_session.execute(delete(Institution))
    await db_session.commit()


async def get_auth_headers_for(client: AsyncClient, email: str, subdomain: str) -> dict:
    host_headers = {"Host": f"{subdomain}.campusdrive.local"}
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass123!"},
        headers=host_headers,
    )
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    token = res.json()["data"]["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "Host": f"{subdomain}.campusdrive.local",
    }


@pytest.mark.asyncio
async def test_application_submission_success_and_duplicate_rejection(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")

    # 1. First Submission -> SUCCESS 201
    submit_payload = {
        "drive_id": env["drive_open"].id,
        "resume_document_id": env["doc1"].id,
    }
    res1 = await client.post("/api/v1/applications", json=submit_payload, headers=stud1_headers)
    assert res1.status_code == 201
    app_data = res1.json()["data"]
    assert app_data["status"] == "APPLIED"
    assert app_data["student_name"] == "Rahul Sharma"
    assert app_data["drive_title"] == "Software Engineer Campus 2026"
    assert len(app_data["stage_history"]) == 1
    assert app_data["stage_history"][0]["to_stage"] == "APPLIED"

    # 2. Duplicate Submission -> CONFLICT 409
    res2 = await client.post("/api/v1/applications", json=submit_payload, headers=stud1_headers)
    assert res2.status_code == 409
    assert "already submitted an active application" in res2.json()["error"]["message"]


@pytest.mark.asyncio
async def test_application_submission_blocks_ineligible_student(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud2_headers = await get_auth_headers_for(client, "priya.cse@sit.edu.in", "sit")

    # Student 2 has 6.20 CGPA, drive requires >= 7.50
    submit_payload = {
        "drive_id": env["drive_open"].id,
        "resume_document_id": env["doc2"].id,
    }
    res = await client.post("/api/v1/applications", json=submit_payload, headers=stud2_headers)
    assert res.status_code == 403
    assert "criteria" in res.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_application_submission_blocks_closed_drive(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")

    submit_payload = {
        "drive_id": env["drive_closed"].id,
        "resume_document_id": env["doc1"].id,
    }
    res = await client.post("/api/v1/applications", json=submit_payload, headers=stud1_headers)
    assert res.status_code == 400
    assert "REGISTRATION_CLOSED" in res.json()["error"]["message"]


@pytest.mark.asyncio
async def test_application_withdrawal_and_reapplication(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")

    # 1. Apply
    res_apply = await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_open"].id, "resume_document_id": env["doc1"].id},
        headers=stud1_headers,
    )
    assert res_apply.status_code == 201
    app_id = res_apply.json()["data"]["id"]

    # 2. Withdraw
    res_withdraw = await client.post(
        f"/api/v1/applications/{app_id}/withdraw",
        json={"reason": "Decided to prepare for higher studies instead"},
        headers=stud1_headers,
    )
    assert res_withdraw.status_code == 200
    withdrawn_data = res_withdraw.json()["data"]
    assert withdrawn_data["status"] == "WITHDRAWN"
    assert withdrawn_data["withdrawal_reason"] == "Decided to prepare for higher studies instead"

    # 3. Re-apply -> Succeeds by re-activating application
    res_reapply = await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_open"].id, "resume_document_id": env["doc1"].id},
        headers=stud1_headers,
    )
    assert res_reapply.status_code == 201
    reapplied_data = res_reapply.json()["data"]
    assert reapplied_data["id"] == app_id
    assert reapplied_data["status"] == "APPLIED"
    assert reapplied_data["withdrawn_at"] is None


@pytest.mark.asyncio
async def test_recruiter_pipeline_access_and_scoping(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")
    rec_assigned_headers = await get_auth_headers_for(client, "recruiter.john@apexcorp.com", "sit")
    rec_unassigned_headers = await get_auth_headers_for(client, "recruiter.alice@apexcorp.com", "sit")

    # Student submits application
    await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_open"].id, "resume_document_id": env["doc1"].id},
        headers=stud1_headers,
    )

    # 1. Assigned Recruiter views pipeline -> SUCCESS 200
    res_assigned = await client.get(
        f"/api/v1/drives/{env['drive_open'].id}/pipeline",
        headers=rec_assigned_headers,
    )
    assert res_assigned.status_code == 200
    pipeline = res_assigned.json()["data"]
    assert pipeline["total_applicants"] == 1
    assert len(pipeline["candidates"]) == 1
    assert pipeline["candidates"][0]["roll_number"] == "SIT26CS001"

    # 2. Unassigned Recruiter views pipeline -> FORBIDDEN 403
    res_unassigned = await client.get(
        f"/api/v1/drives/{env['drive_open'].id}/pipeline",
        headers=rec_unassigned_headers,
    )
    assert res_unassigned.status_code == 403
    assert "not an assigned recruiter" in res_unassigned.json()["error"]["message"]


@pytest.mark.asyncio
async def test_pipeline_stage_transitions_and_history(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")
    rec_assigned_headers = await get_auth_headers_for(client, "recruiter.john@apexcorp.com", "sit")

    # Apply
    res_app = await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_open"].id, "resume_document_id": env["doc1"].id},
        headers=stud1_headers,
    )
    app_id = res_app.json()["data"]["id"]

    # 1. Recruiter shortlists candidate
    res_sl = await client.put(
        f"/api/v1/applications/{app_id}/stage",
        json={"to_stage": "SHORTLISTED", "notes": "Strong academic record and matching project portfolio"},
        headers=rec_assigned_headers,
    )
    assert res_sl.status_code == 200
    assert res_sl.json()["data"]["status"] == "SHORTLISTED"

    # 2. Recruiter moves to IN_INTERVIEW
    res_int = await client.put(
        f"/api/v1/applications/{app_id}/stage",
        json={"to_stage": "IN_INTERVIEW", "notes": "Online coding assessment cleared with 95/100"},
        headers=rec_assigned_headers,
    )
    assert res_int.status_code == 200
    assert res_int.json()["data"]["status"] == "IN_INTERVIEW"

    # 3. Recruiter selects candidate
    res_sel = await client.put(
        f"/api/v1/applications/{app_id}/stage",
        json={"to_stage": "SELECTED", "notes": "Recommended for full-time offer by technical panel"},
        headers=rec_assigned_headers,
    )
    assert res_sel.status_code == 200
    app_final = res_sel.json()["data"]
    assert app_final["status"] == "SELECTED"
    # Stage history contains 4 entries (Initial APPLIED + 3 transitions)
    assert len(app_final["stage_history"]) == 4


@pytest.mark.asyncio
async def test_bulk_stage_transition(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")

    # Apply
    res_app = await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_open"].id, "resume_document_id": env["doc1"].id},
        headers=stud1_headers,
    )
    app_id = res_app.json()["data"]["id"]

    # TPO performs bulk transition to SHORTLISTED
    bulk_payload = {
        "application_ids": [app_id],
        "to_stage": "SHORTLISTED",
        "notes": "Bulk shortlist for Batch 2026",
    }
    res_bulk = await client.post(
        f"/api/v1/drives/{env['drive_open'].id}/pipeline/bulk-stage-transition",
        json=bulk_payload,
        headers=tpo_headers,
    )
    assert res_bulk.status_code == 200
    assert res_bulk.json()["data"]["updated_count"] == 1
    assert res_bulk.json()["data"]["to_stage"] == "SHORTLISTED"


@pytest.mark.asyncio
async def test_get_my_applications_for_student(
    client: AsyncClient,
    setup_applications_test_environment,
):
    env = setup_applications_test_environment
    stud1_headers = await get_auth_headers_for(client, "rahul.cse@sit.edu.in", "sit")

    # Apply
    await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_open"].id, "resume_document_id": env["doc1"].id},
        headers=stud1_headers,
    )

    # Student lists applications
    res = await client.get("/api/v1/applications/my", headers=stud1_headers)
    assert res.status_code == 200
    my_apps = res.json()["data"]
    assert len(my_apps) == 1
    assert my_apps[0]["drive_title"] == "Software Engineer Campus 2026"
    assert my_apps[0]["status"] == "APPLIED"
    assert my_apps[0]["total_ctc"] == 1000000.0