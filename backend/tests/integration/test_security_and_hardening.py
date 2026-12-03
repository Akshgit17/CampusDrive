from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import create_access_token, hash_password
from app.modules.applications.models import Application, ApplicationStageHistory
from app.modules.audit.models import AuditLog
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
from app.modules.interviews.models import (
    InterviewCandidate,
    InterviewPanelist,
    InterviewSession,
    InterviewVenue,
)
from app.modules.offers.models import (
    JoiningRecord,
    Offer,
    OfferDocument,
    OfferPackageComponent,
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
async def setup_security_environment(db_session: AsyncSession):
    # Setup Tenant A (SIT) and Tenant B (MIT)
    inst_a = Institution(
        name="Sahyadri Institute of Technology",
        code="SIT-SEC",
        subdomain="sitsec",
        status="ACTIVE",
        subscription_tier="ENTERPRISE",
        seat_limit=5000,
        primary_color="#2E5BFF",
    )
    inst_b = Institution(
        name="Maharashtra Institute of Technology",
        code="MIT-SEC",
        subdomain="mitsec",
        status="ACTIVE",
        subscription_tier="STANDARD",
        seat_limit=2000,
        primary_color="#10B981",
    )
    db_session.add_all([inst_a, inst_b])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # Tenant A Users
    tpo_a = User(
        email="tpo.a@sitsec.edu",
        password_hash=pwd_hash,
        full_name="TPO Tenant A",
        role=UserRole.PLACEMENT_OFFICER.value,
        institution_id=inst_a.id,
        is_active=True,
    )
    stud_a = User(
        email="student.a@sitsec.edu",
        password_hash=pwd_hash,
        full_name="Student Tenant A",
        role=UserRole.STUDENT.value,
        institution_id=inst_a.id,
        is_active=True,
    )

    # Tenant B Users
    tpo_b = User(
        email="tpo.b@mitsec.edu",
        password_hash=pwd_hash,
        full_name="TPO Tenant B",
        role=UserRole.PLACEMENT_OFFICER.value,
        institution_id=inst_b.id,
        is_active=True,
    )
    stud_b = User(
        email="student.b@mitsec.edu",
        password_hash=pwd_hash,
        full_name="Student Tenant B",
        role=UserRole.STUDENT.value,
        institution_id=inst_b.id,
        is_active=True,
    )
    db_session.add_all([tpo_a, stud_a, tpo_b, stud_b])
    await db_session.flush()

    # Academic hierarchy for Tenant A
    dept_a = Department(institution_id=inst_a.id, name="Computer Science A", code="CSE-A", is_active=True)
    dept_b = Department(institution_id=inst_b.id, name="Computer Science B", code="CSE-B", is_active=True)
    db_session.add_all([dept_a, dept_b])
    await db_session.flush()

    prog_a = DegreeProgram(department_id=dept_a.id, institution_id=inst_a.id, name="B.Tech CSE A")
    prog_b = DegreeProgram(department_id=dept_b.id, institution_id=inst_b.id, name="B.Tech CSE B")
    db_session.add_all([prog_a, prog_b])
    await db_session.flush()

    batch_a = AcademicBatch(institution_id=inst_a.id, degree_program_id=prog_a.id, graduation_year=2026, batch_name="2026 Batch A")
    batch_b = AcademicBatch(institution_id=inst_b.id, degree_program_id=prog_b.id, graduation_year=2026, batch_name="2026 Batch B")
    db_session.add_all([batch_a, batch_b])
    await db_session.flush()

    prof_a = StudentProfile(user_id=stud_a.id, institution_id=inst_a.id, department_id=dept_a.id, batch_id=batch_a.id, roll_number="SIT-A-01", is_verified=True)
    prof_b = StudentProfile(user_id=stud_b.id, institution_id=inst_b.id, department_id=dept_b.id, batch_id=batch_b.id, roll_number="MIT-B-01", is_verified=True)
    db_session.add_all([prof_a, prof_b])
    await db_session.flush()

    acad_a = AcademicRecord(student_id=prof_a.id, institution_id=inst_a.id, current_cgpa=8.5, tenth_percentage=85.0)
    acad_b = AcademicRecord(student_id=prof_b.id, institution_id=inst_b.id, current_cgpa=8.0, tenth_percentage=80.0)
    doc_a = StudentDocument(student_id=prof_a.id, institution_id=inst_a.id, document_type="RESUME", title="ResumeA.pdf", file_path="uploads/a.pdf", file_size_bytes=5000, mime_type="application/pdf", is_default_resume=True)
    doc_b = StudentDocument(student_id=prof_b.id, institution_id=inst_b.id, document_type="RESUME", title="ResumeB.pdf", file_path="uploads/b.pdf", file_size_bytes=5000, mime_type="application/pdf", is_default_resume=True)
    db_session.add_all([acad_a, acad_b, doc_a, doc_b])
    await db_session.flush()

    # Company Partner
    comp = Company(
        legal_name="Global Tech Solutions Private Limited",
        trade_name="GlobalTech",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200MH2020PTC123456",
        website="https://globaltech.com",
        industry="Technology",
        global_status="VERIFIED",
    )
    db_session.add(comp)
    await db_session.flush()

    recruiter_user = User(
        email="recruiter@globaltech.com",
        password_hash=pwd_hash,
        full_name="GlobalTech Recruiter",
        role=UserRole.RECRUITER.value,
        institution_id=inst_a.id,
        is_active=True,
    )
    db_session.add(recruiter_user)
    await db_session.flush()

    mem = CompanyMembership(company_id=comp.id, user_id=recruiter_user.id, company_role="RECRUITER_MEMBER", is_active=True)
    rel_a = InstitutionCompanyRelationship(institution_id=inst_a.id, company_id=comp.id, partnership_status="APPROVED", approved_by_user_id=tpo_a.id)
    db_session.add_all([mem, rel_a])
    await db_session.flush()

    # Placement Drive for Tenant A
    drive_a = PlacementDrive(
        institution_id=inst_a.id,
        company_id=comp.id,
        title="GlobalTech SDE 2026",
        drive_code="DRV-GT-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Pune"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_a.id,
    )
    db_session.add(drive_a)
    await db_session.flush()

    pos_a = JobPosition(drive_id=drive_a.id, role_title="SDE", description="Backend", total_ctc=1000000.0)
    db_session.add(pos_a)
    await db_session.flush()

    # Application for Student A
    app_a = Application(drive_id=drive_a.id, student_id=prof_a.id, resume_document_id=doc_a.id, status="APPLIED")
    db_session.add(app_a)
    await db_session.flush()

    # Institutional policy for Tenant A
    policy_a = PlacementPolicy(
        institution_id=inst_a.id,
        name="Policy Tenant A",
        one_offer_rule=True,
        max_offers_allowed=1,
        max_active_applications=5,
    )
    db_session.add(policy_a)
    await db_session.flush()

    tier_band_a = PolicyTierBand(policy_id=policy_a.id, tier_name="Regular", min_ctc=0.0, max_ctc=15.0, order_rank=1)
    db_session.add(tier_band_a)
    await db_session.flush()

    status_a = StudentPlacementStatus(student_id=prof_a.id, institution_id=inst_a.id, current_status="UNPLACED")
    db_session.add(status_a)
    await db_session.commit()

    yield {
        "inst_a": inst_a,
        "inst_b": inst_b,
        "tpo_a": tpo_a,
        "stud_a": stud_a,
        "prof_a": prof_a,
        "app_a": app_a,
        "drive_a": drive_a,
        "pos_a": pos_a,
        "doc_a": doc_a,
        "tpo_b": tpo_b,
        "stud_b": stud_b,
        "prof_b": prof_b,
        "recruiter": recruiter_user,
    }

    # Teardown
    await db_session.execute(delete(AuditLog))
    await db_session.execute(delete(JoiningRecord))
    await db_session.execute(delete(OfferDocument))
    await db_session.execute(delete(OfferPackageComponent))
    await db_session.execute(delete(Offer))
    await db_session.execute(delete(InterviewCandidate))
    await db_session.execute(delete(InterviewPanelist))
    await db_session.execute(delete(InterviewSession))
    await db_session.execute(delete(InterviewVenue))
    await db_session.execute(delete(CandidateRoundResult))
    await db_session.execute(delete(RecruitmentRound))
    await db_session.execute(delete(ApplicationStageHistory))
    await db_session.execute(delete(Application))
    await db_session.execute(delete(DriveRecruiter))
    await db_session.execute(delete(DriveEligibleBatch))
    await db_session.execute(delete(JobPosition))
    await db_session.execute(delete(PlacementDrive))
    await db_session.execute(delete(CandidateDataAccessLog))
    await db_session.execute(delete(PolicyOverride))
    await db_session.execute(delete(StudentPlacementStatus))
    await db_session.execute(delete(PolicyTierBand))
    await db_session.execute(delete(PlacementPolicy))
    await db_session.execute(delete(StudentDocument))
    await db_session.execute(delete(AcademicRecord))
    await db_session.execute(delete(StudentProfile))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(InstitutionSettings))
    await db_session.execute(delete(CompanyMembership))
    await db_session.execute(delete(InstitutionCompanyRelationship))
    await db_session.execute(delete(Company))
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
async def test_cross_tenant_isolation_boundary_hardening(
    client: AsyncClient,
    setup_security_environment: dict,
):
    # Tenant B user must never access Tenant A's private resources
    env = setup_security_environment
    tpo_b_headers = await get_auth_headers_for(client, env["tpo_b"].email, env["inst_b"].subdomain)

    # 1. Attempt to view Tenant A's placement drive from Tenant B context
    res_drive = await client.get(
        f"/api/v1/drives/{env['drive_a'].id}",
        headers=tpo_b_headers,
    )
    assert res_drive.status_code in [403, 404]

    # 2. Attempt to query Tenant A's student profile from Tenant B context
    res_stud = await client.get(
        f"/api/v1/students/{env['prof_a'].id}",
        headers=tpo_b_headers,
    )
    assert res_stud.status_code in [403, 404]

    # 3. Attempt to query Tenant A's audit logs from Tenant B context -> returns only Tenant B's items
    res_audit = await client.get(
        "/api/v1/audit-logs",
        headers=tpo_b_headers,
    )
    assert res_audit.status_code == 200
    for item in res_audit.json()["data"]["items"]:
        assert item["institution_id"] == env["inst_b"].id


@pytest.mark.asyncio
async def test_role_based_privilege_escalation_hardening(
    client: AsyncClient,
    setup_security_environment: dict,
):
    # Non-admin roles attempting privileged operations must be strictly blocked (403 Forbidden)
    env = setup_security_environment
    stud_a_headers = await get_auth_headers_for(client, env["stud_a"].email, env["inst_a"].subdomain)

    # 1. Student attempts to create an institution (Super Admin only)
    res_inst = await client.post(
        "/api/v1/institutions",
        json={"name": "Hacked University", "code": "HACK", "subdomain": "hack"},
        headers=stud_a_headers,
    )
    assert res_inst.status_code == 403

    # 2. Student attempts to issue an offer (TPO/Recruiter only)
    res_offer = await client.post(
        f"/api/v1/drives/{env['drive_a'].id}/offers",
        json={
            "student_id": env["prof_a"].id,
            "job_position_id": env["pos_a"].id,
            "total_ctc": 9999999.0,
            "decision_deadline": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        },
        headers=stud_a_headers,
    )
    assert res_offer.status_code == 403

    # 3. Student attempts to publish a drive
    res_pub = await client.post(
        f"/api/v1/drives/{env['drive_a'].id}/publish",
        headers=stud_a_headers,
    )
    assert res_pub.status_code == 403


@pytest.mark.asyncio
async def test_duplicate_operations_and_race_condition_idempotency(
    client: AsyncClient,
    setup_security_environment: dict,
):
    # Verify idempotency and rejection of duplicate submissions
    env = setup_security_environment
    tpo_a_headers = await get_auth_headers_for(client, env["tpo_a"].email, env["inst_a"].subdomain)
    stud_a_headers = await get_auth_headers_for(client, env["stud_a"].email, env["inst_a"].subdomain)

    # 1. Duplicate application submission for already applied drive -> 409 Conflict
    dup_app_res = await client.post(
        "/api/v1/applications",
        json={"drive_id": env["drive_a"].id, "resume_document_id": env["doc_a"].id},
        headers=stud_a_headers,
    )
    assert dup_app_res.status_code == 409

    # 2. Issue offer and accept
    deadline = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    offer_res = await client.post(
        f"/api/v1/drives/{env['drive_a'].id}/offers",
        json={
            "student_id": env["prof_a"].id,
            "job_position_id": env["pos_a"].id,
            "total_ctc": 1000000.0,
            "decision_deadline": deadline,
        },
        headers=tpo_a_headers,
    )
    assert offer_res.status_code == 201
    offer_id = offer_res.json()["data"]["id"]

    # Student accepts offer first time -> 200 OK
    accept1 = await client.post(f"/api/v1/offers/{offer_id}/accept", headers=stud_a_headers)
    assert accept1.status_code == 200

    # Idempotent re-acceptance returns 200 OK
    accept2 = await client.post(f"/api/v1/offers/{offer_id}/accept", headers=stud_a_headers)
    assert accept2.status_code == 200

    # Student attempts to decline an already accepted offer -> 400 Bad Request
    decline_res = await client.post(
        f"/api/v1/offers/{offer_id}/decline",
        json={"reason": "Declining after already accepting"},
        headers=stud_a_headers,
    )
    assert decline_res.status_code == 400


@pytest.mark.asyncio
async def test_authentication_token_security_and_revocation(
    client: AsyncClient,
    setup_security_environment: dict,
):
    # Verify rejection of malformed tokens and session revocation on logout
    env = setup_security_environment

    # 1. Malformed token -> 401 Unauthorized
    bad_headers = {"Authorization": "Bearer malformed.bogus.jwt.token", "Host": "sitsec.campusdrive.local"}
    res_bad = await client.get("/api/v1/auth/me", headers=bad_headers)
    assert res_bad.status_code == 401

    # 2. Valid login followed by explicit logout
    host_headers = {"Host": f"{env['inst_a'].subdomain}.campusdrive.local"}
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": env["stud_a"].email, "password": "SecurePass123!"},
        headers=host_headers,
    )
    assert login_res.status_code == 200
    access_token = login_res.json()["data"]["access_token"]
    refresh_token = login_res.cookies.get("campusdrive_refresh_token")

    # Call /me with valid Bearer token
    res_me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert res_me.status_code == 200

    # Call /logout with refresh token
    res_logout = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_token}"},
        cookies={"campusdrive_refresh_token": refresh_token},
    )
    assert res_logout.status_code == 200

    # Refreshing with revoked refresh token must be rejected (401 Unauthorized)
    res_refresh_revoked = await client.post(
        "/api/v1/auth/refresh",
        cookies={"campusdrive_refresh_token": refresh_token},
    )
    assert res_refresh_revoked.status_code == 401
    assert res_refresh_revoked.json()["error"]["code"] == "REVOKED_TOKEN"


@pytest.mark.asyncio
async def test_sql_injection_resilience_and_boundary_handling(
    client: AsyncClient,
    setup_security_environment: dict,
):
    # Verify immunity against SQL injection payloads and graceful handling of out-of-bound IDs
    env = setup_security_environment
    tpo_a_headers = await get_auth_headers_for(client, env["tpo_a"].email, env["inst_a"].subdomain)

    # 1. SQL injection probe in search parameter
    sqli_payload = "'; DROP TABLE users; --"
    res_sqli = await client.get(
        f"/api/v1/students?search={sqli_payload}",
        headers=tpo_a_headers,
    )
    assert res_sqli.status_code == 200
    assert isinstance(res_sqli.json()["data"], list)

    # 2. Out-of-bounds non-existent resource ID
    res_404 = await client.get(
        "/api/v1/drives/999999",
        headers=tpo_a_headers,
    )
    assert res_404.status_code == 404
    assert res_404.json()["success"] is False