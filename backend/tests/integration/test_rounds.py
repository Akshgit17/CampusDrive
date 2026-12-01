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
from app.modules.rounds.models import CandidateRoundResult, RecruitmentRound
from app.modules.students.models import AcademicRecord, StudentDocument, StudentProfile


@pytest.fixture
async def setup_rounds_test_environment(db_session: AsyncSession):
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

    batch = AcademicBatch(
        institution_id=inst.id,
        degree_program_id=prog.id,
        graduation_year=2026,
        batch_name="B.Tech CSE 2026",
    )
    db_session.add(batch)
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # Users
    tpo_user = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT Placement Officer",
        role=UserRole.PLACEMENT_OFFICER,
        institution_id=inst.id,
        is_active=True,
    )
    stud1_user = User(
        email="rahul@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Rahul Sharma",
        role=UserRole.STUDENT,
        institution_id=inst.id,
        is_active=True,
    )
    stud2_user = User(
        email="priya@sit.edu.in",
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

    # Profiles
    prof1 = StudentProfile(
        user_id=stud1_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="SIT26CS001",
        gender="MALE",
        date_of_birth=date(2004, 5, 12),
    )
    prof2 = StudentProfile(
        user_id=stud2_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="SIT26CS002",
        gender="FEMALE",
        date_of_birth=date(2004, 8, 22),
    )
    db_session.add_all([prof1, prof2])
    await db_session.flush()

    acad1 = AcademicRecord(
        student_id=prof1.id,
        institution_id=inst.id,
        current_cgpa=8.50,
        tenth_percentage=85.0,
        active_backlogs=0,
        historical_backlogs=0,
    )
    acad2 = AcademicRecord(
        student_id=prof2.id,
        institution_id=inst.id,
        current_cgpa=7.80,
        tenth_percentage=80.0,
        active_backlogs=0,
        historical_backlogs=0,
    )
    db_session.add_all([acad1, acad2])

    doc1 = StudentDocument(
        student_id=prof1.id,
        institution_id=inst.id,
        document_type="RESUME",
        title="Rahul_Resume.pdf",
        file_path="uploads/resumes/sit/rahul.pdf",
        file_size_bytes=10000,
        mime_type="application/pdf",
        is_default_resume=True,
    )
    doc2 = StudentDocument(
        student_id=prof2.id,
        institution_id=inst.id,
        document_type="RESUME",
        title="Priya_Resume.pdf",
        file_path="uploads/resumes/sit/priya.pdf",
        file_size_bytes=10000,
        mime_type="application/pdf",
        is_default_resume=True,
    )
    db_session.add_all([doc1, doc2])
    await db_session.flush()

    # Company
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

    # Drive
    drive = PlacementDrive(
        institution_id=inst.id,
        company_id=company.id,
        title="Software Engineer Drive 2026",
        drive_code="DRV-RND-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_user.id,
    )
    db_session.add(drive)
    await db_session.flush()

    pos = JobPosition(drive_id=drive.id, role_title="SDE-1", description="Backend", total_ctc=1200000.0)
    rec_link = DriveRecruiter(drive_id=drive.id, recruiter_user_id=recruiter_assigned.id)
    db_session.add_all([pos, rec_link])
    await db_session.flush()

    # Applications for both students
    app1 = Application(drive_id=drive.id, student_id=prof1.id, resume_document_id=doc1.id, status="APPLIED")
    app2 = Application(drive_id=drive.id, student_id=prof2.id, resume_document_id=doc2.id, status="APPLIED")
    db_session.add_all([app1, app2])
    await db_session.commit()

    yield {
        "inst": inst,
        "tpo": tpo_user,
        "stud1": prof1,
        "stud1_user": stud1_user,
        "stud2": prof2,
        "stud2_user": stud2_user,
        "recruiter_assigned": recruiter_assigned,
        "recruiter_unassigned": recruiter_unassigned,
        "drive": drive,
        "app1": app1,
        "app2": app2,
    }

    # Teardown
    await db_session.execute(delete(CandidateDataAccessLog))
    await db_session.execute(delete(CandidateRoundResult))
    await db_session.execute(delete(RecruitmentRound))
    await db_session.execute(delete(ApplicationStageHistory))
    await db_session.execute(delete(Application))
    await db_session.execute(delete(PolicyOverride))
    await db_session.execute(delete(StudentPlacementStatus))
    await db_session.execute(delete(PolicyTierBand))
    await db_session.execute(delete(PlacementPolicy))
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
async def test_round_creation_and_auto_seeding_round1(
    client: AsyncClient,
    setup_rounds_test_environment,
):
    env = setup_rounds_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Create Round 1: Online Assessment with cutoff 70.0
    round1_payload = {
        "round_number": 1,
        "name": "Online Coding Assessment",
        "round_type": "ONLINE_TEST",
        "description": "DSA and problem solving test on HackerRank",
        "cutoff_score": 70.0,
    }
    res1 = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json=round1_payload,
        headers=tpo_headers,
    )
    assert res1.status_code == 201
    r1 = res1.json()["data"]
    assert r1["round_number"] == 1
    assert r1["name"] == "Online Coding Assessment"
    assert r1["cutoff_score"] == 70.0
    # Auto-seeded both active applicants
    assert r1["total_candidates"] == 2
    assert r1["pending_count"] == 2

    # 2. Duplicate round number check -> Conflict 409
    res_dup = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json=round1_payload,
        headers=tpo_headers,
    )
    assert res_dup.status_code == 409


@pytest.mark.asyncio
async def test_bulk_score_csv_import_with_cutoff(
    client: AsyncClient,
    setup_rounds_test_environment,
):
    env = setup_rounds_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # Create Round 1
    r_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 1, "name": "Online Assessment", "round_type": "ONLINE_TEST", "cutoff_score": 70.0},
        headers=tpo_headers,
    )
    round1_id = r_res.json()["data"]["id"]

    # Upload CSV: Rahul passes (85.0 >= 70.0), Priya fails (55.0 < 70.0)
    csv_text = "roll_number,score,feedback\nSIT26CS001,85.0,Strong DSA performance\nSIT26CS002,55.0,Below cutoff in dynamic programming\n"
    files = {"file": ("scores.csv", csv_text.encode("utf-8"), "text/csv")}

    import_res = await client.post(
        f"/api/v1/rounds/{round1_id}/bulk-import",
        files=files,
        headers=tpo_headers,
    )
    assert import_res.status_code == 200
    imp = import_res.json()["data"]
    assert imp["total_rows"] == 2
    assert imp["success_count"] == 2
    assert imp["passed_count"] == 1
    assert imp["failed_count"] == 1

    # Verify results
    results_res = await client.get(f"/api/v1/rounds/{round1_id}/results", headers=tpo_headers)
    assert results_res.status_code == 200
    res_list = results_res.json()["data"]
    assert len(res_list) == 2

    rahul_res = next(r for r in res_list if r["roll_number"] == "SIT26CS001")
    priya_res = next(r for r in res_list if r["roll_number"] == "SIT26CS002")
    assert rahul_res["result_status"] == "PASSED"
    assert rahul_res["score"] == 85.0
    assert priya_res["result_status"] == "FAILED"
    assert priya_res["score"] == 55.0


@pytest.mark.asyncio
async def test_round_completion_and_auto_progression_to_round2(
    client: AsyncClient,
    setup_rounds_test_environment,
):
    env = setup_rounds_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Create Round 1 and Round 2
    r1_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 1, "name": "Online Assessment", "round_type": "ONLINE_TEST", "cutoff_score": 70.0},
        headers=tpo_headers,
    )
    round1_id = r1_res.json()["data"]["id"]

    r2_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 2, "name": "Technical Interview", "round_type": "TECHNICAL_INTERVIEW"},
        headers=tpo_headers,
    )
    round2_id = r2_res.json()["data"]["id"]

    # 2. Score Round 1 via CSV
    csv_text = "roll_number,score\nSIT26CS001,85.0\nSIT26CS002,55.0\n"
    await client.post(
        f"/api/v1/rounds/{round1_id}/bulk-import",
        files={"file": ("scores.csv", csv_text.encode("utf-8"), "text/csv")},
        headers=tpo_headers,
    )

    # 3. Complete Round 1 -> Qualifying candidate (Rahul) advances to Round 2!
    comp_res = await client.post(f"/api/v1/rounds/{round1_id}/complete", headers=tpo_headers)
    assert comp_res.status_code == 200
    assert comp_res.json()["data"]["is_completed"] is True

    # 4. Verify Round 2 contains only Rahul (who PASSED Round 1)
    r2_results = await client.get(f"/api/v1/rounds/{round2_id}/results", headers=tpo_headers)
    assert r2_results.status_code == 200
    cand_r2 = r2_results.json()["data"]
    assert len(cand_r2) == 1
    assert cand_r2[0]["roll_number"] == "SIT26CS001"
    assert cand_r2[0]["result_status"] == "PENDING"


@pytest.mark.asyncio
async def test_sequential_progression_invariant_enforcement(
    client: AsyncClient,
    setup_rounds_test_environment,
):
    env = setup_rounds_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # Create Round 1 & Round 2
    r1 = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 1, "name": "Online Assessment", "round_type": "ONLINE_TEST"},
        headers=tpo_headers,
    )
    round1_id = r1.json()["data"]["id"]

    r2 = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 2, "name": "Technical Interview", "round_type": "TECHNICAL_INTERVIEW"},
        headers=tpo_headers,
    )
    round2_id = r2.json()["data"]["id"]

    # Mark Priya as FAILED in Round 1
    r1_results = await client.get(f"/api/v1/rounds/{round1_id}/results", headers=tpo_headers)
    priya_r1 = next(r for r in r1_results.json()["data"] if r["roll_number"] == "SIT26CS002")
    await client.put(
        f"/api/v1/rounds/results/{priya_r1['id']}",
        json={"result_status": "FAILED", "score": 40.0},
        headers=tpo_headers,
    )

    # Attempt to import Priya into Round 2 via CSV -> Blocked by prerequisite check!
    csv_text = "roll_number,score,status\nSIT26CS002,90.0,PASSED\n"
    import_res = await client.post(
        f"/api/v1/rounds/{round2_id}/bulk-import",
        files={"file": ("scores.csv", csv_text.encode("utf-8"), "text/csv")},
        headers=tpo_headers,
    )
    assert import_res.status_code == 200
    imp = import_res.json()["data"]
    assert imp["success_count"] == 0
    assert len(imp["errors"]) == 1
    assert "did not pass prerequisite Round 1" in imp["errors"][0]


@pytest.mark.asyncio
async def test_final_round_completion_advances_to_selected(
    client: AsyncClient,
    setup_rounds_test_environment,
):
    env = setup_rounds_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Create single final round
    r_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 1, "name": "Final Leadership Interview", "round_type": "FINAL_INTERVIEW"},
        headers=tpo_headers,
    )
    round_id = r_res.json()["data"]["id"]

    # 2. Mark Rahul as PASSED
    results = await client.get(f"/api/v1/rounds/{round_id}/results", headers=tpo_headers)
    rahul_res = next(r for r in results.json()["data"] if r["roll_number"] == "SIT26CS001")
    await client.put(
        f"/api/v1/rounds/results/{rahul_res['id']}",
        json={"result_status": "PASSED", "score": 95.0, "evaluator_feedback": "Exceptional candidate"},
        headers=tpo_headers,
    )

    # 3. Complete round -> Rahul's application automatically transitions to SELECTED
    comp_res = await client.post(f"/api/v1/rounds/{round_id}/complete", headers=tpo_headers)
    assert comp_res.status_code == 200

    # 4. Verify Application is SELECTED
    app_res = await client.get(f"/api/v1/applications/{env['app1'].id}", headers=tpo_headers)
    assert app_res.status_code == 200
    app_data = app_res.json()["data"]
    assert app_data["status"] == "SELECTED"


@pytest.mark.asyncio
async def test_recruiter_drive_scoping_for_rounds(
    client: AsyncClient,
    setup_rounds_test_environment,
):
    env = setup_rounds_test_environment
    rec_assigned_headers = await get_auth_headers_for(client, "recruiter.john@apexcorp.com", "sit")
    rec_unassigned_headers = await get_auth_headers_for(client, "recruiter.alice@apexcorp.com", "sit")

    # Assigned recruiter creates round -> SUCCESS 201
    res_ok = await client.post(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        json={"round_number": 1, "name": "Recruiter Assessment", "round_type": "ONLINE_TEST"},
        headers=rec_assigned_headers,
    )
    assert res_ok.status_code == 201

    # Unassigned recruiter attempts to view rounds -> FORBIDDEN 403
    res_forbid = await client.get(
        f"/api/v1/drives/{env['drive'].id}/rounds",
        headers=rec_unassigned_headers,
    )
    assert res_forbid.status_code == 403
    assert "not an assigned recruiter" in res_forbid.json()["error"]["message"]