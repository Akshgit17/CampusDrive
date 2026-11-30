from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
from app.modules.auth.models import User, UserSession
from app.modules.companies.models import Company, InstitutionCompanyRelationship
from app.modules.drives.models import DriveEligibleBatch, JobPosition, PlacementDrive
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
from app.modules.students.models import AcademicRecord, StudentProfile


@pytest.fixture
async def setup_policies_test_environment(db_session: AsyncSession):
    # 1. Primary Institution (SIT)
    inst_sit = Institution(
        name="Sahyadri Institute of Technology",
        code="SIT",
        subdomain="sit",
        status="ACTIVE",
        subscription_tier="ENTERPRISE",
        seat_limit=5000,
        primary_color="#2E5BFF",
    )
    # 2. Secondary Institution (IIT) for multi-tenant isolation testing
    inst_iit = Institution(
        name="Indian Institute of Technology",
        code="IIT",
        subdomain="iit",
        status="ACTIVE",
        subscription_tier="ENTERPRISE",
        seat_limit=3000,
        primary_color="#FF5722",
    )
    db_session.add_all([inst_sit, inst_iit])
    await db_session.flush()

    # Departments & Batches for SIT
    dept_sit = Department(institution_id=inst_sit.id, name="Computer Science", code="CSE", is_active=True)
    db_session.add(dept_sit)
    await db_session.flush()

    prog_sit = DegreeProgram(department_id=dept_sit.id, institution_id=inst_sit.id, name="B.Tech CSE")
    db_session.add(prog_sit)
    await db_session.flush()

    batch_sit = AcademicBatch(
        institution_id=inst_sit.id,
        degree_program_id=prog_sit.id,
        graduation_year=2026,
        batch_name="B.Tech CSE 2026",
    )
    db_session.add(batch_sit)

    # Departments & Batches for IIT
    dept_iit = Department(institution_id=inst_iit.id, name="Computer Science", code="CS", is_active=True)
    db_session.add(dept_iit)
    await db_session.flush()

    prog_iit = DegreeProgram(department_id=dept_iit.id, institution_id=inst_iit.id, name="B.Tech CS")
    db_session.add(prog_iit)
    await db_session.flush()

    batch_iit = AcademicBatch(
        institution_id=inst_iit.id,
        degree_program_id=prog_iit.id,
        graduation_year=2026,
        batch_name="B.Tech CS 2026",
    )
    db_session.add(batch_iit)
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # Users for SIT
    tpo_sit = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT Placement Officer",
        role=UserRole.PLACEMENT_OFFICER,
        institution_id=inst_sit.id,
        is_active=True,
    )
    student_user_sit = User(
        email="student.sit@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT Student Candidate",
        role=UserRole.STUDENT,
        institution_id=inst_sit.id,
        is_active=True,
    )

    # Users for IIT
    tpo_iit = User(
        email="tpo@iit.ac.in",
        password_hash=pwd_hash,
        full_name="IIT Placement Officer",
        role=UserRole.PLACEMENT_OFFICER,
        institution_id=inst_iit.id,
        is_active=True,
    )
    student_user_iit = User(
        email="student.iit@iit.ac.in",
        password_hash=pwd_hash,
        full_name="IIT Student Candidate",
        role=UserRole.STUDENT,
        institution_id=inst_iit.id,
        is_active=True,
    )

    db_session.add_all([tpo_sit, student_user_sit, tpo_iit, student_user_iit])
    await db_session.flush()

    # Student Profiles
    profile_sit = StudentProfile(
        user_id=student_user_sit.id,
        institution_id=inst_sit.id,
        department_id=dept_sit.id,
        batch_id=batch_sit.id,
        roll_number="SIT2026CS001",
        gender="MALE",
        date_of_birth=date(2004, 5, 12),
    )
    profile_iit = StudentProfile(
        user_id=student_user_iit.id,
        institution_id=inst_iit.id,
        department_id=dept_iit.id,
        batch_id=batch_iit.id,
        roll_number="IIT2026CS001",
        gender="FEMALE",
        date_of_birth=date(2004, 3, 15),
    )
    db_session.add_all([profile_sit, profile_iit])
    await db_session.flush()

    # Partner Company
    company = Company(
        legal_name="Apex Global Technologies",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200KA2021PTC111222",
        website="https://apexglobal.tech",
        industry="Information Technology",
        global_status="VERIFIED",
    )
    db_session.add(company)
    await db_session.flush()

    rel_sit = InstitutionCompanyRelationship(
        institution_id=inst_sit.id,
        company_id=company.id,
        partnership_status="APPROVED",
        approved_by_user_id=tpo_sit.id,
    )
    rel_iit = InstitutionCompanyRelationship(
        institution_id=inst_iit.id,
        company_id=company.id,
        partnership_status="APPROVED",
        approved_by_user_id=tpo_iit.id,
    )
    db_session.add_all([rel_sit, rel_iit])
    await db_session.flush()

    # Drives for SIT
    drive_sit_regular = PlacementDrive(
        institution_id=inst_sit.id,
        company_id=company.id,
        title="Software Engineer - Mass 2026",
        drive_code="DRV-SIT-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_sit.id,
    )
    drive_sit_dream = PlacementDrive(
        institution_id=inst_sit.id,
        company_id=company.id,
        title="Member Technical Staff - Dream 2026",
        drive_code="DRV-SIT-02",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Hyderabad"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_sit.id,
    )
    db_session.add_all([drive_sit_regular, drive_sit_dream])
    await db_session.flush()

    pos_sit_reg = JobPosition(
        drive_id=drive_sit_regular.id,
        role_title="Associate Software Engineer",
        description="Core software development",
        total_ctc=500000.0,
    )
    pos_sit_dream = JobPosition(
        drive_id=drive_sit_dream.id,
        role_title="Backend Engineer",
        description="Scalable distributed systems",
        total_ctc=900000.0,
    )
    db_session.add_all([pos_sit_reg, pos_sit_dream])

    # Drive for IIT
    drive_iit = PlacementDrive(
        institution_id=inst_iit.id,
        company_id=company.id,
        title="Research Scientist - IIT 2026",
        drive_code="DRV-IIT-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_iit.id,
    )
    db_session.add(drive_iit)
    await db_session.flush()

    pos_iit = JobPosition(
        drive_id=drive_iit.id,
        role_title="AI Research Engineer",
        description="Generative AI research",
        total_ctc=2400000.0,
    )
    db_session.add(pos_iit)

    await db_session.commit()

    yield {
        "inst_sit": inst_sit,
        "inst_iit": inst_iit,
        "tpo_sit": tpo_sit,
        "student_sit": profile_sit,
        "student_user_sit": student_user_sit,
        "tpo_iit": tpo_iit,
        "student_iit": profile_iit,
        "student_user_iit": student_user_iit,
        "drive_sit_regular": drive_sit_regular,
        "drive_sit_dream": drive_sit_dream,
        "drive_iit": drive_iit,
    }

    # Teardown
    await db_session.execute(delete(PolicyOverride))
    await db_session.execute(delete(StudentPlacementStatus))
    await db_session.execute(delete(PolicyTierBand))
    await db_session.execute(delete(PlacementPolicy))
    await db_session.execute(delete(JobPosition))
    await db_session.execute(delete(PlacementDrive))
    await db_session.execute(delete(InstitutionCompanyRelationship))
    await db_session.execute(delete(Company))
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
async def test_institutional_policy_creation_and_custom_tier_bands(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Configure Custom Policy with 4 Custom Tiers
    policy_payload = {
        "name": "SIT Strict Placement Regulations 2026",
        "description": "Institutional placement guidelines with 4 custom tiers and 1.5x dream upgrade threshold",
        "one_offer_rule": True,
        "max_offers_allowed": 1,
        "max_active_applications": 3,
        "allow_dream_upgrade": True,
        "dream_upgrade_multiplier": 1.50,
        "enforce_debarment": True,
        "tier_bands": [
            {"tier_name": "Tier 4 - Mass Recruitment", "min_ctc": 0.0, "max_ctc": 450000.0, "order_rank": 1},
            {"tier_name": "Tier 3 - Core & Specialist", "min_ctc": 450000.0, "max_ctc": 800000.0, "order_rank": 2},
            {"tier_name": "Tier 2 - Dream", "min_ctc": 800000.0, "max_ctc": 1500000.0, "order_rank": 3},
            {"tier_name": "Tier 1 - Super Dream", "min_ctc": 1500000.0, "max_ctc": None, "order_rank": 4},
        ],
    }

    create_resp = await client.post(
        "/api/v1/policies/active",
        json=policy_payload,
        headers=tpo_headers,
    )
    assert create_resp.status_code == 200
    data = create_resp.json()["data"]
    assert data["name"] == "SIT Strict Placement Regulations 2026"
    assert data["max_active_applications"] == 3
    assert len(data["tier_bands"]) == 4
    assert data["tier_bands"][0]["tier_name"] == "Tier 4 - Mass Recruitment"
    assert data["tier_bands"][3]["tier_name"] == "Tier 1 - Super Dream"
    assert data["tier_bands"][3]["max_ctc"] is None

    # 2. Retrieve Active Policy
    get_resp = await client.get("/api/v1/policies/active", headers=tpo_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["id"] == data["id"]


@pytest.mark.asyncio
async def test_multi_tenant_policy_isolation(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    tpo_sit_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")
    tpo_iit_headers = await get_auth_headers_for(client, "tpo@iit.ac.in", "iit")

    # 1. Configure SIT Policy: Strict One Offer, NO Dream Upgrades, Max Apps = 2
    sit_policy_payload = {
        "name": "SIT Strict Single Offer Policy",
        "one_offer_rule": True,
        "max_active_applications": 2,
        "allow_dream_upgrade": False,  # Strict One Job, no exceptions
        "enforce_debarment": True,
    }
    await client.post("/api/v1/policies/active", json=sit_policy_payload, headers=tpo_sit_headers)

    # 2. Configure IIT Policy: Multiple Offers Allowed, Max Apps = 10, Dream Upgrades Allowed
    iit_policy_payload = {
        "name": "IIT Open Placement Policy",
        "one_offer_rule": False,
        "max_offers_allowed": 3,
        "max_active_applications": 10,
        "allow_dream_upgrade": True,
        "enforce_debarment": True,
    }
    await client.post("/api/v1/policies/active", json=iit_policy_payload, headers=tpo_iit_headers)

    # 3. Mark SIT student as PLACED
    await client.put(
        f"/api/v1/policies/students/{env['student_sit'].id}/status",
        json={"current_status": "PLACED", "current_highest_ctc": 500000.0, "current_tier_rank": 1},
        headers=tpo_sit_headers,
    )

    # Check SIT student compliance on SIT dream drive -> BLOCKED by SIT's One Offer Rule!
    chk_sit = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_dream"].id},
        headers=tpo_sit_headers,
    )
    assert chk_sit.status_code == 200
    res_sit = chk_sit.json()["data"]
    assert res_sit["is_policy_compliant"] is False
    assert any("One Student, One Job" in r for r in res_sit["failing_reasons"])

    # 4. Mark IIT student as PLACED
    await client.put(
        f"/api/v1/policies/students/{env['student_iit'].id}/status",
        json={"current_status": "PLACED", "current_highest_ctc": 1200000.0, "current_tier_rank": 2},
        headers=tpo_iit_headers,
    )

    # Check IIT student compliance on IIT drive -> ALLOWED by IIT's policy!
    chk_iit = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_iit"].id, "drive_id": env["drive_iit"].id},
        headers=tpo_iit_headers,
    )
    assert chk_iit.status_code == 200
    res_iit = chk_iit.json()["data"]
    assert res_iit["is_policy_compliant"] is True


@pytest.mark.asyncio
async def test_policy_document_upload_and_download(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")
    student_headers = await get_auth_headers_for(client, "student.sit@sit.edu.in", "sit")

    # 1. TPO uploads PDF policy document
    pdf_content = b"%PDF-1.4 Official Institutional Placement Guidelines Document Content 2026"
    files = {"file": ("Official_Placement_Policy_2026.pdf", pdf_content, "application/pdf")}

    upload_resp = await client.post(
        "/api/v1/policies/active/document",
        files=files,
        headers=tpo_headers,
    )
    assert upload_resp.status_code == 200
    doc_data = upload_resp.json()["data"]
    assert doc_data["policy_document_name"] == "Official_Placement_Policy_2026.pdf"
    assert doc_data["policy_document_path"] is not None

    # 2. Student downloads document
    dl_resp = await client.get("/api/v1/policies/active/document", headers=student_headers)
    assert dl_resp.status_code == 200
    assert dl_resp.content == pdf_content


@pytest.mark.asyncio
async def test_debarment_and_application_caps_enforcement(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Configure policy with max 2 active apps
    await client.post(
        "/api/v1/policies/active",
        json={"name": "SIT Standard", "max_active_applications": 2, "enforce_debarment": True},
        headers=tpo_headers,
    )

    # 2. Debar student for unexcused interview absence
    future_date = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    await client.put(
        f"/api/v1/policies/students/{env['student_sit'].id}/status",
        json={
            "current_status": "DEBARRED",
            "debarred_until": future_date,
            "debarment_reason": "No-show for Round 2 technical interview without prior notice",
        },
        headers=tpo_headers,
    )

    # 3. Check compliance -> Fails on debarment
    chk_resp = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_regular"].id},
        headers=tpo_headers,
    )
    assert chk_resp.status_code == 200
    res = chk_resp.json()["data"]
    assert res["is_policy_compliant"] is False
    assert any("debarred" in r.lower() for r in res["failing_reasons"])

    # 4. Remove debarment, but set active applications count to 2 (limit reached)
    await client.put(
        f"/api/v1/policies/students/{env['student_sit'].id}/status",
        json={
            "current_status": "UNPLACED",
            "debarred_until": None,
            "debarment_reason": None,
            "active_applications_count": 2,
        },
        headers=tpo_headers,
    )

    # Check compliance -> Fails on application cap
    chk_resp2 = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_regular"].id},
        headers=tpo_headers,
    )
    assert chk_resp2.status_code == 200
    res2 = chk_resp2.json()["data"]
    assert res2["is_policy_compliant"] is False
    assert any("Maximum concurrent active application cap reached" in r for r in res2["failing_reasons"])


@pytest.mark.asyncio
async def test_one_student_one_job_and_dream_upgrade_logic(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Configure 3-Tier Policy with 1.5x Multiplier
    await client.post(
        "/api/v1/policies/active",
        json={
            "name": "SIT Tier Upgrade Policy",
            "one_offer_rule": True,
            "allow_dream_upgrade": True,
            "dream_upgrade_multiplier": 1.50,
            "tier_bands": [
                {"tier_name": "Tier 3 - Regular", "min_ctc": 0.0, "max_ctc": 600000.0, "order_rank": 1},
                {"tier_name": "Tier 2 - Dream", "min_ctc": 600000.0, "max_ctc": 1200000.0, "order_rank": 2},
                {"tier_name": "Tier 1 - Super Dream", "min_ctc": 1200000.0, "max_ctc": None, "order_rank": 3},
            ],
        },
        headers=tpo_headers,
    )

    # 2. Student is currently PLACED with 5.0 LPA (Tier 3, Rank 1)
    await client.put(
        f"/api/v1/policies/students/{env['student_sit'].id}/status",
        json={
            "current_status": "PLACED",
            "current_highest_ctc": 500000.0,
            "current_tier_rank": 1,
            "active_applications_count": 0,
        },
        headers=tpo_headers,
    )

    # 3. Check Drive 1 (5.0 LPA Regular Drive) -> Fails (cannot apply to same tier)
    chk_reg = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_regular"].id},
        headers=tpo_headers,
    )
    assert chk_reg.status_code == 200
    assert chk_reg.json()["data"]["is_policy_compliant"] is False

    # 4. Check Drive 2 (9.0 LPA Dream Drive) -> 9.0L >= 5.0L * 1.5 (7.5L) and Rank 2 > Rank 1 -> PASSES!
    chk_dream = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_dream"].id},
        headers=tpo_headers,
    )
    assert chk_dream.status_code == 200
    assert chk_dream.json()["data"]["is_policy_compliant"] is True


@pytest.mark.asyncio
async def test_pre_application_student_policy_impact_simulator(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    student_headers = await get_auth_headers_for(client, "student.sit@sit.edu.in", "sit")

    # Run Pre-Application Simulator on Dream Drive (9 LPA)
    sim_resp = await client.get(
        f"/api/v1/policies/drives/{env['drive_sit_dream'].id}/simulate-impact",
        headers=student_headers,
    )
    assert sim_resp.status_code == 200
    sim = sim_resp.json()["data"]

    # Verify simulation projection
    assert sim["can_apply"] is True
    assert sim["target_ctc"] == 900000.0
    assert sim["target_tier_name"] == "Tier 2 - Dream"
    assert sim["projected_applications_if_applied"] == 1

    # Verify projected impact on potential offer
    impact = sim["projected_impact_on_offer"]
    assert impact["resulting_placement_status"] == "PLACED"
    assert impact["resulting_tier_name"] == "Tier 2 - Dream"
    assert "Tier 3 - Regular" in impact["locked_tiers"]
    assert "Tier 2 - Dream" in impact["locked_tiers"]
    assert "Tier 1 - Super Dream" in impact["remaining_upgradeable_tiers"]
    # 9L * 1.5 = 13.5L
    assert impact["next_min_ctc_required_for_upgrade"] == 1350000.0


@pytest.mark.asyncio
async def test_manual_policy_override_workflow(
    client: AsyncClient,
    setup_policies_test_environment,
):
    env = setup_policies_test_environment
    tpo_headers = await get_auth_headers_for(client, "tpo@sit.edu.in", "sit")

    # 1. Debar student
    await client.put(
        f"/api/v1/policies/students/{env['student_sit'].id}/status",
        json={"current_status": "DEBARRED", "debarment_reason": "Medical emergency unexcused absence"},
        headers=tpo_headers,
    )

    # Compliance fails
    chk1 = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_regular"].id},
        headers=tpo_headers,
    )
    assert chk1.status_code == 200
    assert chk1.json()["data"]["is_policy_compliant"] is False

    # 2. TPO issues a DEBARMENT_PARDON Override
    override_payload = {
        "student_id": env["student_sit"].id,
        "override_type": "DEBARMENT_PARDON",
        "justification": "Verified medical emergency certificate submitted to placement cell",
    }
    ovr_resp = await client.post(
        "/api/v1/policies/overrides",
        json=override_payload,
        headers=tpo_headers,
    )
    assert ovr_resp.status_code == 201
    assert ovr_resp.json()["data"]["override_type"] == "DEBARMENT_PARDON"

    # 3. Check compliance again -> PASSES with override applied!
    chk2 = await client.post(
        "/api/v1/policies/check-compliance",
        json={"student_id": env["student_sit"].id, "drive_id": env["drive_sit_regular"].id},
        headers=tpo_headers,
    )
    assert chk2.status_code == 200
    res2 = chk2.json()["data"]
    assert res2["is_policy_compliant"] is True
    assert res2["active_override_applied"] is True