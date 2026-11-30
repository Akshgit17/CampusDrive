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
async def setup_company_environment(db_session: AsyncSession):
    # Setup test institutions and TPO users
    inst_a = Institution(
        name="Sahyadri Institute of Technology",
        code="SIT",
        subdomain="sit",
        status="ACTIVE",
        subscription_tier="PRO",
        seat_limit=4000,
        primary_color="#2E5BFF",
    )
    inst_b = Institution(
        name="MIT World Peace University",
        code="MITWPU",
        subdomain="mitwpu",
        status="ACTIVE",
        subscription_tier="STARTER",
        seat_limit=1500,
        primary_color="#FF5722",
    )
    db_session.add_all([inst_a, inst_b])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # SIT TPO
    sit_tpo = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Dr. Sanjay Patil",
        institution_id=inst_a.id,
        role=UserRole.PLACEMENT_OFFICER.value,
        is_active=True,
        is_verified=True,
    )
    # MIT TPO
    mit_tpo = User(
        email="tpo@mitwpu.edu.in",
        password_hash=pwd_hash,
        full_name="Prof. Sunita Rao",
        institution_id=inst_b.id,
        role=UserRole.PLACEMENT_OFFICER.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add_all([sit_tpo, mit_tpo])
    await db_session.commit()

    yield {
        "inst_a": inst_a,
        "inst_b": inst_b,
        "sit_tpo": sit_tpo,
        "mit_tpo": mit_tpo,
    }

    # Teardown
    await db_session.execute(delete(CandidateDataAccessLog))
    await db_session.execute(delete(StudentProfile))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(CompanyVerificationCheck))
    await db_session.execute(delete(CompanyVerificationDocument))
    await db_session.execute(delete(CompanyVerificationRequest))
    await db_session.execute(delete(InstitutionCompanyRelationship))
    await db_session.execute(delete(CompanyMembership))
    await db_session.execute(delete(CompanyDomain))
    await db_session.execute(delete(CompanyInvitation))
    await db_session.execute(delete(Company))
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
async def test_option_a_invitation_issuance_and_validation(
    client: AsyncClient, setup_company_environment: dict
):
    env = setup_company_environment
    token = await get_token_for(client, env["sit_tpo"].email)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. TPO issues invitation
    payload = {
        "company_name": "Zentrix Labs",
        "contact_email": "campus@zentrixlabs.com",
        "contact_person": "Pooja Hegde",
    }
    res_invite = await client.post("/api/v1/companies/invitations", json=payload, headers=headers)
    assert res_invite.status_code == 201
    body = res_invite.json()["data"]
    invitation_token = body["invitation_token"]
    assert invitation_token is not None
    assert body["status"] == "PENDING"

    # 2. Duplicate active invitation fails with 409 Conflict
    res_dup = await client.post("/api/v1/companies/invitations", json=payload, headers=headers)
    assert res_dup.status_code == 409

    # 3. Public validation endpoint validates token
    res_val = await client.get(f"/api/v1/companies/invitations/{invitation_token}")
    assert res_val.status_code == 200
    val_body = res_val.json()["data"]
    assert val_body["is_valid"] is True
    assert val_body["company_name"] == "Zentrix Labs"
    assert val_body["institution_name"] == "Sahyadri Institute of Technology"


@pytest.mark.asyncio
async def test_option_a_acceptance_and_global_deduplication(
    client: AsyncClient, setup_company_environment: dict
):
    env = setup_company_environment
    sit_token = await get_token_for(client, env["sit_tpo"].email)
    sit_headers = {"Authorization": f"Bearer {sit_token}"}

    # SIT invites Zentrix Labs
    res_inv1 = await client.post(
        "/api/v1/companies/invitations",
        json={"company_name": "Zentrix Labs", "contact_email": "pooja@zentrixlabs.com"},
        headers=sit_headers,
    )
    token1 = res_inv1.json()["data"]["invitation_token"]

    # Zentrix Admin accepts invitation
    accept_payload = {
        "admin_name": "Pooja Hegde",
        "password": "StrongRecruiterPass123!",
        "phone_number": "+919876599999",
        "legal_name": "Zentrix Labs Private Limited",
        "trade_name": "Zentrix",
        "business_type": "PRIVATE_LIMITED",
        "registration_number": "U72200KA2021PTC145678",
        "pan": "AAACZ1234F",
        "website": "https://zentrixlabs.com",
        "industry": "Information Technology",
        "description": "Enterprise cloud security software provider",
    }
    res_accept1 = await client.post(f"/api/v1/companies/invitations/{token1}/accept", json=accept_payload)
    assert res_accept1.status_code == 201
    comp1 = res_accept1.json()["data"]["company"]
    comp1_id = comp1["id"]
    assert comp1["legal_name"] == "Zentrix Labs Private Limited"

    # Re-using accepted token must fail
    res_reuse = await client.post(f"/api/v1/companies/invitations/{token1}/accept", json=accept_payload)
    assert res_reuse.status_code in [400, 409]

    # Now MIT invites the same company using CIN deduplication
    mit_token = await get_token_for(client, env["mit_tpo"].email)
    mit_headers = {"Authorization": f"Bearer {mit_token}"}

    res_inv2 = await client.post(
        "/api/v1/companies/invitations",
        json={"company_name": "Zentrix Labs", "contact_email": "hr.mit@zentrixlabs.com"},
        headers=mit_headers,
    )
    token2 = res_inv2.json()["data"]["invitation_token"]

    accept_payload2 = accept_payload.copy()
    accept_payload2["admin_name"] = "Rahul Verma"
    res_accept2 = await client.post(f"/api/v1/companies/invitations/{token2}/accept", json=accept_payload2)
    assert res_accept2.status_code == 201
    comp2 = res_accept2.json()["data"]["company"]

    # Global Deduplication Invariant: Company ID must be IDENTICAL!
    assert comp2["id"] == comp1_id


@pytest.mark.asyncio
async def test_kyc_verification_and_partnership_approval(
    client: AsyncClient, setup_company_environment: dict
):
    env = setup_company_environment
    sit_token = await get_token_for(client, env["sit_tpo"].email)
    sit_headers = {"Authorization": f"Bearer {sit_token}"}

    # Invite and accept
    res_inv = await client.post(
        "/api/v1/companies/invitations",
        json={"company_name": "Razorpay", "contact_email": "campus@razorpay.com"},
        headers=sit_headers,
    )
    token = res_inv.json()["data"]["invitation_token"]

    res_accept = await client.post(
        f"/api/v1/companies/invitations/{token}/accept",
        json={
            "admin_name": "Vikram Sethi",
            "password": "SecurePassword123!",
            "legal_name": "Razorpay Software Private Limited",
            "business_type": "PRIVATE_LIMITED",
            "website": "https://razorpay.com",
            "industry": "FinTech",
        },
    )
    assert res_accept.status_code == 201
    company_id = res_accept.json()["data"]["company"]["id"]
    company_jwt = res_accept.json()["data"]["access_token"]
    company_headers = {"Authorization": f"Bearer {company_jwt}"}

    # Submit KYC verification
    kyc_res = await client.post(
        f"/api/v1/companies/{company_id}/verification",
        json={
            "registration_number": "U72200KA2013PTC097321",
            "pan": "AABCR4567K",
            "gstin": "29AABCR4567K1Z5",
        },
        headers=company_headers,
    )
    assert kyc_res.status_code == 201
    assert kyc_res.json()["data"]["status"] == "VERIFIED"

    # TPO approves partnership
    approve_res = await client.post(
        f"/api/v1/companies/{company_id}/approve-partnership",
        json={"action": "APPROVE", "partnership_tier": "TIER_1_MARQUEE"},
        headers=sit_headers,
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["data"]["partnership_status"] == "APPROVED"
    assert approve_res.json()["data"]["partnership_tier"] == "TIER_1_MARQUEE"


@pytest.mark.asyncio
async def test_recruiter_invitation_and_candidate_access_logging(
    client: AsyncClient, setup_company_environment: dict, db_session: AsyncSession
):
    env = setup_company_environment
    sit_token = await get_token_for(client, env["sit_tpo"].email)
    sit_headers = {"Authorization": f"Bearer {sit_token}"}

    # Onboard company
    res_inv = await client.post(
        "/api/v1/companies/invitations",
        json={"company_name": "Zoho", "contact_email": "campus@zohocorp.com"},
        headers=sit_headers,
    )
    token = res_inv.json()["data"]["invitation_token"]

    res_accept = await client.post(
        f"/api/v1/companies/invitations/{token}/accept",
        json={
            "admin_name": "Sridhar Vembu",
            "password": "SecurePassword123!",
            "legal_name": "Zoho Corporation Private Limited",
            "website": "https://zoho.com",
            "industry": "SaaS",
        },
    )
    comp_id = res_accept.json()["data"]["company"]["id"]
    comp_jwt = res_accept.json()["data"]["access_token"]
    comp_headers = {"Authorization": f"Bearer {comp_jwt}"}

    # Company admin invites another recruiter
    res_recruiter = await client.post(
        f"/api/v1/companies/{comp_id}/recruiters",
        json={
            "full_name": "Manoj Kumar",
            "email": "manoj.k@zohocorp.com",
            "company_role": "RECRUITER_MEMBER",
        },
        headers=comp_headers,
    )
    assert res_recruiter.status_code == 201
    assert res_recruiter.json()["data"]["email"] == "manoj.k@zohocorp.com"

    # Setup a student to simulate candidate data access log
    dept = Department(institution_id=env["inst_a"].id, name="CSE", code="CSE")
    db_session.add(dept)
    await db_session.flush()

    prog = DegreeProgram(department_id=dept.id, institution_id=env["inst_a"].id, name="B.Tech")
    db_session.add(prog)
    await db_session.flush()

    batch = AcademicBatch(institution_id=env["inst_a"].id, degree_program_id=prog.id, graduation_year=2026, batch_name="2026")
    db_session.add(batch)
    await db_session.flush()

    student_user = User(
        email="candidate@sit.edu.in",
        password_hash=hash_password("Pass123!"),
        full_name="Candidate Student",
        institution_id=env["inst_a"].id,
        role=UserRole.STUDENT.value,
    )
    db_session.add(student_user)
    await db_session.flush()

    profile = StudentProfile(
        user_id=student_user.id,
        institution_id=env["inst_a"].id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="21CSE9999",
    )
    db_session.add(profile)
    await db_session.flush()

    # Log candidate access
    from app.modules.companies.service import CompanyService
    service = CompanyService(db_session)
    await service.log_candidate_access(
        recruiter_user_id=res_accept.json()["data"]["user_id"],
        student_profile_id=profile.id,
        access_type="VIEW_PROFILE",
        ip_address="192.168.1.10",
    )
    await db_session.commit()

    # Query audit logs
    res_logs = await client.get(f"/api/v1/companies/{comp_id}/access-logs", headers=comp_headers)
    assert res_logs.status_code == 200
    logs = res_logs.json()["data"]
    assert len(logs) == 1
    assert logs[0]["access_type"] == "VIEW_PROFILE"
    assert logs[0]["student_roll_number"] == "21CSE9999"