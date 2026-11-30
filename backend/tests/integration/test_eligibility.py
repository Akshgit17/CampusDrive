from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
from app.modules.auth.models import User, UserSession
from app.modules.companies.models import Company, InstitutionCompanyRelationship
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
    FacultyDepartmentMapping,
    Institution,
    InstitutionSettings,
)
from app.modules.students.models import AcademicRecord, StudentProfile


@pytest.fixture
async def setup_eligibility_test_environment(db_session: AsyncSession):
    # 1. Institution, Departments (CSE & ECE), Programs, Batches
    institution = Institution(
        name="Sahyadri Institute of Technology",
        code="SIT",
        subdomain="sit",
        status="ACTIVE",
        subscription_tier="PRO",
        seat_limit=4000,
        primary_color="#2E5BFF",
    )
    db_session.add(institution)
    await db_session.flush()

    dept_cse = Department(institution_id=institution.id, name="Computer Science & Engineering", code="CSE", is_active=True)
    dept_ece = Department(institution_id=institution.id, name="Electronics & Communication", code="ECE", is_active=True)
    db_session.add_all([dept_cse, dept_ece])
    await db_session.flush()

    prog_cse = DegreeProgram(department_id=dept_cse.id, institution_id=institution.id, name="B.Tech CSE")
    prog_ece = DegreeProgram(department_id=dept_ece.id, institution_id=institution.id, name="B.Tech ECE")
    db_session.add_all([prog_cse, prog_ece])
    await db_session.flush()

    batch_cse = AcademicBatch(
        institution_id=institution.id,
        degree_program_id=prog_cse.id,
        graduation_year=2026,
        batch_name="B.Tech CSE 2026",
    )
    batch_ece = AcademicBatch(
        institution_id=institution.id,
        degree_program_id=prog_ece.id,
        graduation_year=2026,
        batch_name="B.Tech ECE 2026",
    )
    db_session.add_all([batch_cse, batch_ece])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # 2. TPO User
    tpo_user = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Dr. Sanjay Patil",
        institution_id=institution.id,
        role=UserRole.PLACEMENT_OFFICER.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add(tpo_user)
    await db_session.flush()

    # 3. Four Diverse Test Students:
    # Student 1: CSE, CGPA 8.0, 1 Backlog
    # Student 2: ECE, CGPA 8.0, 0 Backlogs
    # Student 3: ECE, CGPA 8.0, 1 Backlog
    # Student 4: CSE, CGPA 7.0, 0 Backlogs
    student_specs = [
        ("s1@sit.edu.in", "Student One", dept_cse.id, batch_cse.id, "21CSE0001", 8.0, 85.0, 1),
        ("s2@sit.edu.in", "Student Two", dept_ece.id, batch_ece.id, "21ECE0002", 8.0, 85.0, 0),
        ("s3@sit.edu.in", "Student Three", dept_ece.id, batch_ece.id, "21ECE0003", 8.0, 85.0, 1),
        ("s4@sit.edu.in", "Student Four", dept_cse.id, batch_cse.id, "21CSE0004", 7.0, 85.0, 0),
    ]

    created_students = []
    for email, name, dept_id, b_id, roll, cgpa, tenth, backlogs in student_specs:
        u = User(
            email=email,
            password_hash=pwd_hash,
            full_name=name,
            institution_id=institution.id,
            role=UserRole.STUDENT.value,
            is_active=True,
            is_verified=True,
        )
        db_session.add(u)
        await db_session.flush()

        p = StudentProfile(
            user_id=u.id,
            institution_id=institution.id,
            department_id=dept_id,
            batch_id=b_id,
            roll_number=roll,
        )
        db_session.add(p)
        await db_session.flush()

        a = AcademicRecord(
            student_id=p.id,
            institution_id=institution.id,
            current_cgpa=cgpa,
            tenth_percentage=tenth,
            active_backlogs=backlogs,
        )
        db_session.add(a)
        created_students.append((u, p, a))

    # 4. Approved Partner Company & Drive
    company = Company(
        legal_name="Zentrix Labs Private Limited",
        trade_name="Zentrix",
        business_type="PRIVATE_LIMITED",
        website="https://zentrixlabs.com",
        industry="Technology",
        global_status="VERIFIED",
    )
    db_session.add(company)
    await db_session.flush()

    relationship = InstitutionCompanyRelationship(
        institution_id=institution.id,
        company_id=company.id,
        partnership_status="APPROVED",
        approved_by_user_id=tpo_user.id,
    )
    db_session.add(relationship)
    await db_session.flush()

    drive = PlacementDrive(
        institution_id=institution.id,
        company_id=company.id,
        title="Software Engineer 2026",
        drive_code="DRV-ELIG-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_user.id,
    )
    db_session.add(drive)
    await db_session.flush()

    pos = JobPosition(
        drive_id=drive.id,
        role_title="Backend Engineer",
        description="Python backend development",
        total_ctc=1200000.0,
    )
    db_session.add(pos)

    # Both batches are eligible
    b_assoc1 = DriveEligibleBatch(drive_id=drive.id, batch_id=batch_cse.id)
    b_assoc2 = DriveEligibleBatch(drive_id=drive.id, batch_id=batch_ece.id)
    db_session.add_all([b_assoc1, b_assoc2])
    await db_session.commit()

    yield {
        "institution": institution,
        "tpo_user": tpo_user,
        "drive": drive,
        "students": created_students,
    }

    # Teardown
    await db_session.execute(delete(EligibilityEvaluationCriteriaResult))
    await db_session.execute(delete(EligibilityEvaluation))
    await db_session.execute(delete(EligibilityOverride))
    await db_session.execute(delete(EligibilityRuleVersion))
    await db_session.execute(delete(EligibilityRule))
    await db_session.execute(delete(DriveRecruiter))
    await db_session.execute(delete(DriveEligibleBatch))
    await db_session.execute(delete(JobPosition))
    await db_session.execute(delete(PlacementDrive))
    await db_session.execute(delete(InstitutionCompanyRelationship))
    await db_session.execute(delete(Company))
    await db_session.execute(delete(AcademicRecord))
    await db_session.execute(delete(StudentProfile))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(InstitutionSettings))
    await db_session.execute(delete(UserSession))
    await db_session.execute(delete(User))
    await db_session.execute(delete(Institution))
    await db_session.commit()


async def get_token_for(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass123!"},
    )
    assert res.status_code == 200
    return res.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_rule_creation_and_versioning(
    client: AsyncClient, setup_eligibility_test_environment: dict
):
    env = setup_eligibility_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}
    drive_id = env["drive"].id

    # 1. Save Version 1
    ast_v1 = {
        "type": "AND",
        "conditions": [
            {"field": "current_cgpa", "operator": "gte", "value": 7.0},
        ],
    }
    res_v1 = await client.post(
        f"/api/v1/drives/{drive_id}/rules",
        json={"name": "Standard 7.0 CGPA Cutoff", "rule_ast": ast_v1},
        headers=tpo_headers,
    )
    assert res_v1.status_code == 201
    body_v1 = res_v1.json()["data"]
    assert body_v1["version_number"] == 1

    # 2. Save Version 2 (Stricter cutoff)
    ast_v2 = {
        "type": "AND",
        "conditions": [
            {"field": "current_cgpa", "operator": "gte", "value": 8.0},
            {"field": "tenth_percentage", "operator": "gte", "value": 75.0},
        ],
    }
    res_v2 = await client.post(
        f"/api/v1/drives/{drive_id}/rules",
        json={"name": "Revised 8.0 CGPA Cutoff", "rule_ast": ast_v2},
        headers=tpo_headers,
    )
    assert res_v2.status_code == 201
    body_v2 = res_v2.json()["data"]
    assert body_v2["version_number"] == 2

    # 3. Query active rule
    res_rule = await client.get(f"/api/v1/drives/{drive_id}/rules", headers=tpo_headers)
    assert res_rule.status_code == 200
    rule = res_rule.json()["data"]
    assert rule["active_version_number"] == 2
    assert rule["total_versions"] == 2
    assert rule["active_rule_ast"]["conditions"][0]["value"] == 8.0


@pytest.mark.asyncio
async def test_complex_nested_ast_evaluation_and_explainability(
    client: AsyncClient, setup_eligibility_test_environment: dict
):
    env = setup_eligibility_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}
    drive_id = env["drive"].id

    # Rule: CGPA >= 7.5 AND (Dept in ["CSE"] OR Active Backlogs == 0)
    complex_ast = {
        "type": "AND",
        "conditions": [
            {"field": "current_cgpa", "operator": "gte", "value": 7.5},
            {
                "type": "OR",
                "conditions": [
                    {"field": "department_code", "operator": "in", "value": ["CSE"]},
                    {"field": "active_backlogs", "operator": "lte", "value": 0},
                ],
            },
        ],
    }
    await client.post(
        f"/api/v1/drives/{drive_id}/rules",
        json={"name": "Complex Core Placement Criteria", "rule_ast": complex_ast},
        headers=tpo_headers,
    )

    students = env["students"]
    s1_user, s1_profile, _ = students[0]  # CSE, CGPA 8.0, 1 Backlog -> EXPECT: PASS
    s2_user, s2_profile, _ = students[1]  # ECE, CGPA 8.0, 0 Backlogs -> EXPECT: PASS
    s3_user, s3_profile, _ = students[2]  # ECE, CGPA 8.0, 1 Backlog -> EXPECT: FAIL
    s4_user, s4_profile, _ = students[3]  # CSE, CGPA 7.0, 0 Backlogs -> EXPECT: FAIL

    # Evaluate S1 (CSE, CGPA 8.0, 1 Backlog) -> PASS
    s1_token = await get_token_for(client, s1_user.email)
    res_s1 = await client.get(f"/api/v1/drives/{drive_id}/my-eligibility", headers={"Authorization": f"Bearer {s1_token}"})
    assert res_s1.status_code == 200
    assert res_s1.json()["data"]["is_eligible"] is True

    # Evaluate S2 (ECE, CGPA 8.0, 0 Backlogs) -> PASS
    s2_token = await get_token_for(client, s2_user.email)
    res_s2 = await client.get(f"/api/v1/drives/{drive_id}/my-eligibility", headers={"Authorization": f"Bearer {s2_token}"})
    assert res_s2.status_code == 200
    assert res_s2.json()["data"]["is_eligible"] is True

    # Evaluate S3 (ECE, CGPA 8.0, 1 Backlog) -> FAIL
    s3_token = await get_token_for(client, s3_user.email)
    res_s3 = await client.get(f"/api/v1/drives/{drive_id}/my-eligibility", headers={"Authorization": f"Bearer {s3_token}"})
    assert res_s3.status_code == 200
    data_s3 = res_s3.json()["data"]
    assert data_s3["is_eligible"] is False
    assert len(data_s3["criteria_breakdown"]) > 0

    # Evaluate S4 (CSE, CGPA 7.0, 0 Backlogs) -> FAIL
    s4_token = await get_token_for(client, s4_user.email)
    res_s4 = await client.get(f"/api/v1/drives/{drive_id}/my-eligibility", headers={"Authorization": f"Bearer {s4_token}"})
    assert res_s4.status_code == 200
    data_s4 = res_s4.json()["data"]
    assert data_s4["is_eligible"] is False
    assert any("current_cgpa" in r for r in data_s4["failing_reasons"])


@pytest.mark.asyncio
async def test_tpo_preflight_simulation(
    client: AsyncClient, setup_eligibility_test_environment: dict
):
    env = setup_eligibility_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}
    drive_id = env["drive"].id

    # Test simulation on CGPA >= 7.5 AND Active Backlogs <= 0
    sim_ast = {
        "type": "AND",
        "conditions": [
            {"field": "current_cgpa", "operator": "gte", "value": 7.5},
            {"field": "active_backlogs", "operator": "lte", "value": 0},
        ],
    }
    # Out of 4 students:
    # S1: 8.0 CGPA, 1 backlog -> Ineligible
    # S2: 8.0 CGPA, 0 backlogs -> Eligible
    # S3: 8.0 CGPA, 1 backlog -> Ineligible
    # S4: 7.0 CGPA, 0 backlogs -> Ineligible
    # Total evaluated: 4. Total eligible: 1 (S2). Rate: 25.0%.
    res_sim = await client.post(
        f"/api/v1/drives/{drive_id}/simulate",
        json={"rule_ast": sim_ast},
        headers=tpo_headers,
    )
    assert res_sim.status_code == 200
    sim = res_sim.json()["data"]
    assert sim["total_candidates_evaluated"] == 4
    assert sim["total_eligible"] == 1
    assert sim["total_ineligible"] == 3
    assert sim["overall_eligibility_rate_percent"] == 25.0
    assert len(sim["department_breakdown"]) == 2


@pytest.mark.asyncio
async def test_manual_tpo_override_workflow(
    client: AsyncClient, setup_eligibility_test_environment: dict
):
    env = setup_eligibility_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}
    drive_id = env["drive"].id

    # Rule: CGPA >= 7.5
    await client.post(
        f"/api/v1/drives/{drive_id}/rules",
        json={"name": "7.5 CGPA Filter", "rule_ast": {"field": "current_cgpa", "operator": "gte", "value": 7.5}},
        headers=tpo_headers,
    )

    s4_user, s4_profile, _ = env["students"][3]  # Has 7.0 CGPA (Normally Ineligible)
    s4_token = await get_token_for(client, s4_user.email)
    s4_headers = {"Authorization": f"Bearer {s4_token}"}

    # Verify S4 is initially ineligible
    res_before = await client.get(f"/api/v1/drives/{drive_id}/my-eligibility", headers=s4_headers)
    assert res_before.json()["data"]["is_eligible"] is False
    assert res_before.json()["data"]["is_overridden"] is False

    # TPO grants manual override
    res_override = await client.post(
        f"/api/v1/drives/{drive_id}/overrides",
        json={
            "student_id": s4_profile.id,
            "is_override_eligible": True,
            "reason": "Special Dean approval for Smart India Hackathon 1st Prize Winner.",
        },
        headers=tpo_headers,
    )
    assert res_override.status_code == 201
    assert res_override.json()["data"]["is_override_eligible"] is True

    # S4 re-evaluates -> now returns is_eligible = True with audit reason
    res_after = await client.get(f"/api/v1/drives/{drive_id}/my-eligibility", headers=s4_headers)
    assert res_after.status_code == 200
    data_after = res_after.json()["data"]
    assert data_after["is_eligible"] is True
    assert data_after["is_overridden"] is True
    assert "Smart India Hackathon" in data_after["override_reason"]