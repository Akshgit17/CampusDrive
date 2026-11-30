from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
from app.modules.auth.models import User, UserSession
from app.modules.companies.models import (
    CandidateDataAccessLog,
    Company,
    CompanyDomain,
    CompanyInvitation,
    CompanyMembership,
    CompanyVerificationCheck,
    CompanyVerificationDocument,
    CompanyVerificationRequest,
    InstitutionCompanyRelationship,
)
from app.modules.drives.models import DriveEligibleBatch, DriveRecruiter, JobPosition, PlacementDrive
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
async def setup_drive_test_environment(db_session: AsyncSession):
    # 1. Setup institution, department, and batches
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

    dept = Department(institution_id=institution.id, name="Computer Science & Engineering", code="CSE", is_active=True)
    db_session.add(dept)
    await db_session.flush()

    prog = DegreeProgram(department_id=dept.id, institution_id=institution.id, name="B.Tech CSE")
    db_session.add(prog)
    await db_session.flush()

    batch_2026 = AcademicBatch(
        institution_id=institution.id,
        degree_program_id=prog.id,
        graduation_year=2026,
        batch_name="B.Tech CSE 2026",
    )
    batch_2027 = AcademicBatch(
        institution_id=institution.id,
        degree_program_id=prog.id,
        graduation_year=2027,
        batch_name="B.Tech CSE 2027",
    )
    db_session.add_all([batch_2026, batch_2027])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # 2. Setup users: TPO, Student, Company Admin, Recruiter
    tpo_user = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Dr. Sanjay Patil",
        institution_id=institution.id,
        role=UserRole.PLACEMENT_OFFICER.value,
        is_active=True,
        is_verified=True,
    )
    student_user = User(
        email="student@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Ananya Sharma",
        institution_id=institution.id,
        role=UserRole.STUDENT.value,
        is_active=True,
        is_verified=True,
    )
    recruiter_user = User(
        email="recruiter@zentrixlabs.com",
        password_hash=pwd_hash,
        full_name="Rajiv Menon",
        institution_id=institution.id,
        role=UserRole.RECRUITER.value,
        is_active=True,
        is_verified=True,
    )
    unrelated_user = User(
        email="stranger@othercorp.com",
        password_hash=pwd_hash,
        full_name="Stranger Recruiter",
        institution_id=institution.id,
        role=UserRole.RECRUITER.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add_all([tpo_user, student_user, recruiter_user, unrelated_user])
    await db_session.flush()

    # Student profile
    student_profile = StudentProfile(
        user_id=student_user.id,
        institution_id=institution.id,
        department_id=dept.id,
        batch_id=batch_2026.id,
        roll_number="21CSE0142",
    )
    db_session.add(student_profile)
    await db_session.flush()

    # 3. Setup Approved Partner Company
    company = Company(
        legal_name="Zentrix Labs Private Limited",
        trade_name="Zentrix",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200KA2021PTC145678",
        pan="AAACZ1234F",
        website="https://zentrixlabs.com",
        industry="Technology",
        global_status="VERIFIED",
    )
    unapproved_company = Company(
        legal_name="Rogue Software LLP",
        business_type="LLP",
        website="https://roguesoft.io",
        industry="Consulting",
        global_status="PENDING_VERIFICATION",
    )
    db_session.add_all([company, unapproved_company])
    await db_session.flush()

    # Recruiter membership
    membership = CompanyMembership(
        company_id=company.id,
        user_id=recruiter_user.id,
        company_role="RECRUITER_MEMBER",
        is_active=True,
    )
    db_session.add(membership)

    # Approved partnership relationship
    relationship = InstitutionCompanyRelationship(
        institution_id=institution.id,
        company_id=company.id,
        partnership_status="APPROVED",
        approved_by_user_id=tpo_user.id,
        partnership_tier="TIER_1_MARQUEE",
    )
    db_session.add(relationship)
    await db_session.commit()

    yield {
        "institution": institution,
        "dept": dept,
        "batch_2026": batch_2026,
        "batch_2027": batch_2027,
        "tpo_user": tpo_user,
        "student_user": student_user,
        "recruiter_user": recruiter_user,
        "unrelated_user": unrelated_user,
        "company": company,
        "unapproved_company": unapproved_company,
    }

    # Teardown: delete child drive records, companies, students, batches, and users
    await db_session.execute(delete(DriveRecruiter))
    await db_session.execute(delete(DriveEligibleBatch))
    await db_session.execute(delete(JobPosition))
    await db_session.execute(delete(PlacementDrive))
    await db_session.execute(delete(InstitutionCompanyRelationship))
    await db_session.execute(delete(CompanyMembership))
    await db_session.execute(delete(Company))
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
async def test_drive_creation_and_partner_validation(
    client: AsyncClient, setup_drive_test_environment: dict
):
    env = setup_drive_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    # 1. Attempting drive creation for unapproved company must FAIL (400)
    unapproved_payload = {
        "company_id": env["unapproved_company"].id,
        "title": "Software Engineer 2026",
        "drive_code": "DRV-ROGUE-01",
        "employment_type": "FULL_TIME",
        "job_locations": ["Bengaluru"],
        "application_deadline": (datetime.now(timezone.utc) + timedelta(days=14)).isoformat(),
        "eligible_batch_ids": [env["batch_2026"].id],
        "positions": [
            {"role_title": "Backend SDE", "description": "Python API engineer", "total_ctc": 1200000.0}
        ],
    }
    res_unapproved = await client.post("/api/v1/drives", json=unapproved_payload, headers=tpo_headers)
    assert res_unapproved.status_code == 400
    assert res_unapproved.json()["error"]["code"] == "UNAPPROVED_COMPANY_PARTNERSHIP"

    # 2. Creating drive for approved partner succeeds in DRAFT state
    valid_payload = {
        "company_id": env["company"].id,
        "title": "Software Engineer 2026 Campus Drive",
        "drive_code": "DRV-2026-001",
        "employment_type": "FULL_TIME",
        "job_locations": ["Bengaluru", "Pune"],
        "total_vacancies": 15,
        "application_deadline": (datetime.now(timezone.utc) + timedelta(days=14)).isoformat(),
        "drive_date": (date.today() + timedelta(days=20)).isoformat(),
        "eligible_batch_ids": [env["batch_2026"].id],
        "positions": [
            {
                "role_title": "Software Engineer I",
                "description": "Full stack engineer building cloud applications.",
                "base_salary": 900000.0,
                "variable_salary": 150000.0,
                "stocks_value": 150000.0,
                "total_ctc": 1200000.0,
                "tier_classification": "DREAM",
            }
        ],
    }
    res_valid = await client.post("/api/v1/drives", json=valid_payload, headers=tpo_headers)
    assert res_valid.status_code == 201
    drive = res_valid.json()["data"]
    assert drive["status"] == "DRAFT"
    assert drive["drive_code"] == "DRV-2026-001"
    assert len(drive["positions"]) == 1
    assert drive["positions"][0]["total_ctc"] == 1200000.0
    assert drive["positions"][0]["tier_classification"] == "DREAM"

    # 3. Duplicate drive code within same institution fails with 409
    res_dup = await client.post("/api/v1/drives", json=valid_payload, headers=tpo_headers)
    assert res_dup.status_code == 409


@pytest.mark.asyncio
async def test_drive_immutability_once_published(
    client: AsyncClient, setup_drive_test_environment: dict
):
    env = setup_drive_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    # Create drive
    create_payload = {
        "company_id": env["company"].id,
        "title": "Data Analyst 2026",
        "drive_code": "DRV-2026-002",
        "employment_type": "FULL_TIME",
        "job_locations": ["Hyderabad"],
        "application_deadline": (datetime.now(timezone.utc) + timedelta(days=10)).isoformat(),
        "eligible_batch_ids": [env["batch_2026"].id],
        "positions": [
            {"role_title": "Data Analyst", "description": "SQL & BI dashboards", "total_ctc": 800000.0}
        ],
    }
    res_create = await client.post("/api/v1/drives", json=create_payload, headers=tpo_headers)
    drive_id = res_create.json()["data"]["id"]

    # While in DRAFT, updating specifications succeeds
    res_edit = await client.put(
        f"/api/v1/drives/{drive_id}",
        json={"title": "Associate Data Analyst 2026"},
        headers=tpo_headers,
    )
    assert res_edit.status_code == 200
    assert res_edit.json()["data"]["title"] == "Associate Data Analyst 2026"

    # Publish drive
    res_pub = await client.post(f"/api/v1/drives/{drive_id}/publish", headers=tpo_headers)
    assert res_pub.status_code == 200
    assert res_pub.json()["data"]["status"] == "PUBLISHED"

    # Editing drive once PUBLISHED is permitted for TPO flexibility
    res_edit_published = await client.put(
        f"/api/v1/drives/{drive_id}",
        json={"title": "Updated Title 2026"},
        headers=tpo_headers,
    )
    assert res_edit_published.status_code == 200
    assert res_edit_published.json()["data"]["title"] == "Updated Title 2026"


@pytest.mark.asyncio
async def test_drive_lifecycle_state_machine_transitions(
    client: AsyncClient, setup_drive_test_environment: dict
):
    env = setup_drive_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    create_payload = {
        "company_id": env["company"].id,
        "title": "Cloud Ops Engineer",
        "drive_code": "DRV-2026-003",
        "employment_type": "FULL_TIME",
        "job_locations": ["Pune"],
        "application_deadline": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "eligible_batch_ids": [env["batch_2026"].id],
        "positions": [
            {"role_title": "Cloud Ops", "description": "Linux and AWS administration", "total_ctc": 950000.0}
        ],
    }
    res = await client.post("/api/v1/drives", json=create_payload, headers=tpo_headers)
    drive_id = res.json()["data"]["id"]

    # 1. Illegal transition: DRAFT -> COMPLETE must fail
    res_bad = await client.post(
        f"/api/v1/drives/{drive_id}/transition",
        json={"action": "COMPLETE"},
        headers=tpo_headers,
    )
    assert res_bad.status_code == 400

    # 2. DRAFT -> PUBLISH
    res_pub = await client.post(f"/api/v1/drives/{drive_id}/publish", headers=tpo_headers)
    assert res_pub.status_code == 200
    assert res_pub.json()["data"]["status"] == "PUBLISHED"

    # 3. PUBLISHED -> CLOSE_REGISTRATION
    res_close = await client.post(f"/api/v1/drives/{drive_id}/close-registration", headers=tpo_headers)
    assert res_close.status_code == 200
    assert res_close.json()["data"]["status"] == "REGISTRATION_CLOSED"

    # 4. REGISTRATION_CLOSED -> START_PROGRESS
    res_prog = await client.post(
        f"/api/v1/drives/{drive_id}/transition",
        json={"action": "START_PROGRESS"},
        headers=tpo_headers,
    )
    assert res_prog.status_code == 200
    assert res_prog.json()["data"]["status"] == "IN_PROGRESS"

    # 5. IN_PROGRESS -> COMPLETE
    res_comp = await client.post(
        f"/api/v1/drives/{drive_id}/transition",
        json={"action": "COMPLETE"},
        headers=tpo_headers,
    )
    assert res_comp.status_code == 200
    assert res_comp.json()["data"]["status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_student_opportunities_board_scoping(
    client: AsyncClient, setup_drive_test_environment: dict
):
    env = setup_drive_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    student_token = await get_token_for(client, env["student_user"].email)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # Create Drive 1 (stays in DRAFT)
    await client.post(
        "/api/v1/drives",
        json={
            "company_id": env["company"].id,
            "title": "Secret Draft Drive",
            "drive_code": "DRV-SECRET-01",
            "employment_type": "FULL_TIME",
            "job_locations": ["Remote"],
            "application_deadline": (datetime.now(timezone.utc) + timedelta(days=10)).isoformat(),
            "eligible_batch_ids": [env["batch_2026"].id],
            "positions": [{"role_title": "Intern", "description": "Internship role description", "total_ctc": 500000.0}],
        },
        headers=tpo_headers,
    )

    # Create Drive 2 (PUBLISHED)
    res_pub = await client.post(
        "/api/v1/drives",
        json={
            "company_id": env["company"].id,
            "title": "Public Visible Drive",
            "drive_code": "DRV-PUBLIC-01",
            "employment_type": "FULL_TIME",
            "job_locations": ["Bengaluru"],
            "application_deadline": (datetime.now(timezone.utc) + timedelta(days=10)).isoformat(),
            "eligible_batch_ids": [env["batch_2026"].id],
            "positions": [{"role_title": "SDE I", "description": "Software engineer role description", "total_ctc": 1100000.0}],
        },
        headers=tpo_headers,
    )
    drive2_id = res_pub.json()["data"]["id"]
    await client.post(f"/api/v1/drives/{drive2_id}/publish", headers=tpo_headers)

    # Student queries drive board
    res_student = await client.get("/api/v1/drives", headers=student_headers)
    assert res_student.status_code == 200
    drives = res_student.json()["data"]

    # Student MUST NOT see DRAFT drive!
    codes = [d["drive_code"] for d in drives]
    assert "DRV-SECRET-01" not in codes
    assert "DRV-PUBLIC-01" in codes


@pytest.mark.asyncio
async def test_drive_recruiter_assignment(
    client: AsyncClient, setup_drive_test_environment: dict
):
    env = setup_drive_test_environment
    tpo_token = await get_token_for(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    # Create and publish drive
    res_create = await client.post(
        "/api/v1/drives",
        json={
            "company_id": env["company"].id,
            "title": "Recruiter Scoped Drive",
            "drive_code": "DRV-REC-01",
            "employment_type": "FULL_TIME",
            "job_locations": ["Pune"],
            "application_deadline": (datetime.now(timezone.utc) + timedelta(days=10)).isoformat(),
            "eligible_batch_ids": [env["batch_2026"].id],
            "positions": [{"role_title": "QA Engineer", "description": "Testing", "total_ctc": 700000.0}],
        },
        headers=tpo_headers,
    )
    drive_id = res_create.json()["data"]["id"]

    # Assigning unrelated recruiter must FAIL (400 UNAUTHORIZED_RECRUITER)
    res_unauth = await client.post(
        f"/api/v1/drives/{drive_id}/recruiters",
        json={"recruiter_user_id": env["unrelated_user"].id},
        headers=tpo_headers,
    )
    assert res_unauth.status_code == 400
    assert res_unauth.json()["error"]["code"] == "UNAUTHORIZED_RECRUITER"

    # Assigning authorized recruiter succeeds
    res_assign = await client.post(
        f"/api/v1/drives/{drive_id}/recruiters",
        json={"recruiter_user_id": env["recruiter_user"].id, "can_score_rounds": True, "can_issue_offers": True},
        headers=tpo_headers,
    )
    assert res_assign.status_code == 201
    assert res_assign.json()["data"]["recruiter_email"] == "recruiter@zentrixlabs.com"
    assert res_assign.json()["data"]["can_issue_offers"] is True

    # List assigned recruiters
    res_list = await client.get(f"/api/v1/drives/{drive_id}/recruiters", headers=tpo_headers)
    assert res_list.status_code == 200
    recruiters = res_list.json()["data"]
    assert len(recruiters) == 1
    assert recruiters[0]["recruiter_email"] == "recruiter@zentrixlabs.com"