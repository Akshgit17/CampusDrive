import io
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
async def setup_offers_test_environment(db_session: AsyncSession):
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
    stud3_user = User(
        email="amit@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Amit Kumar",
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
        email="recruiter.other@othercorp.com",
        password_hash=pwd_hash,
        full_name="Other Recruiter",
        role=UserRole.RECRUITER,
        institution_id=inst.id,
        is_active=True,
    )
    db_session.add_all([tpo_user, stud1_user, stud2_user, stud3_user, recruiter_assigned, recruiter_unassigned])
    await db_session.flush()

    # Profiles
    prof1 = StudentProfile(user_id=stud1_user.id, institution_id=inst.id, department_id=dept.id, batch_id=batch.id, roll_number="2026CSE001", is_verified=True)
    prof2 = StudentProfile(user_id=stud2_user.id, institution_id=inst.id, department_id=dept.id, batch_id=batch.id, roll_number="2026CSE002", is_verified=True)
    prof3 = StudentProfile(user_id=stud3_user.id, institution_id=inst.id, department_id=dept.id, batch_id=batch.id, roll_number="2026CSE003", is_verified=True)
    db_session.add_all([prof1, prof2, prof3])
    await db_session.flush()

    # Academic Records
    rec1 = AcademicRecord(student_id=prof1.id, institution_id=inst.id, tenth_percentage=90.0, twelfth_percentage=88.0, current_cgpa=8.5, active_backlogs=0, historical_backlogs=0)
    rec2 = AcademicRecord(student_id=prof2.id, institution_id=inst.id, tenth_percentage=85.0, twelfth_percentage=82.0, current_cgpa=8.2, active_backlogs=0, historical_backlogs=0)
    rec3 = AcademicRecord(student_id=prof3.id, institution_id=inst.id, tenth_percentage=80.0, twelfth_percentage=78.0, current_cgpa=7.8, active_backlogs=0, historical_backlogs=0)
    db_session.add_all([rec1, rec2, rec3])
    await db_session.flush()

    # Resumes
    doc1 = StudentDocument(student_id=prof1.id, institution_id=inst.id, document_type="RESUME", title="Rahul_Resume.pdf", file_path="uploads/resumes/sit/rahul.pdf", file_size_bytes=10000, mime_type="application/pdf", is_default_resume=True)
    doc2 = StudentDocument(student_id=prof2.id, institution_id=inst.id, document_type="RESUME", title="Priya_Resume.pdf", file_path="uploads/resumes/sit/priya.pdf", file_size_bytes=10000, mime_type="application/pdf", is_default_resume=True)
    doc3 = StudentDocument(student_id=prof3.id, institution_id=inst.id, document_type="RESUME", title="Amit_Resume.pdf", file_path="uploads/resumes/sit/amit.pdf", file_size_bytes=10000, mime_type="application/pdf", is_default_resume=True)
    db_session.add_all([doc1, doc2, doc3])
    await db_session.flush()

    # Company & Relationship
    company = Company(
        legal_name="Apex Global Technologies",
        trade_name="Apex Tech",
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

    # Placement Drive
    drive = PlacementDrive(
        institution_id=inst.id,
        company_id=company.id,
        title="Apex SDE Recruitment 2026",
        drive_code="DRV-APEX-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Bengaluru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_user.id,
    )
    db_session.add(drive)
    await db_session.flush()

    pos1 = JobPosition(drive_id=drive.id, role_title="Software Development Engineer - I", description="Core Platform", total_ctc=1200000.0)
    pos2 = JobPosition(drive_id=drive.id, role_title="Quality Assurance Engineer", description="Automation", total_ctc=800000.0)
    rec_link = DriveRecruiter(drive_id=drive.id, recruiter_user_id=recruiter_assigned.id)
    db_session.add_all([pos1, pos2, rec_link])
    await db_session.flush()

    # Applications
    app1 = Application(drive_id=drive.id, student_id=prof1.id, resume_document_id=doc1.id, status="IN_INTERVIEW")
    app2 = Application(drive_id=drive.id, student_id=prof2.id, resume_document_id=doc2.id, status="IN_INTERVIEW")
    app3 = Application(drive_id=drive.id, student_id=prof3.id, resume_document_id=doc3.id, status="IN_INTERVIEW")
    db_session.add_all([app1, app2, app3])
    await db_session.commit()

    yield {
        "inst": inst,
        "tpo": tpo_user,
        "stud1": prof1,
        "stud1_user": stud1_user,
        "stud2": prof2,
        "stud2_user": stud2_user,
        "stud3": prof3,
        "stud3_user": stud3_user,
        "recruiter_assigned": recruiter_assigned,
        "recruiter_unassigned": recruiter_unassigned,
        "company": company,
        "drive": drive,
        "pos1": pos1,
        "pos2": pos2,
        "app1": app1,
        "app2": app2,
        "app3": app3,
    }

    # Teardown
    await db_session.execute(delete(JoiningRecord))
    await db_session.execute(delete(OfferDocument))
    await db_session.execute(delete(OfferPackageComponent))
    await db_session.execute(delete(Offer))
    await db_session.execute(delete(ApplicationStageHistory))
    await db_session.execute(delete(Application))
    await db_session.execute(delete(CandidateDataAccessLog))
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
async def test_issue_offer_and_duplicate_prevention(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    deadline = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

    # 1. TPO issues offer to student Rahul with compensation breakdown
    res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud1"].id,
            "job_position_id": env["pos1"].id,
            "total_ctc": 1200000.0,
            "decision_deadline": deadline,
            "expected_joining_date": "2026-07-01",
            "package_components": [
                {"component_name": "Base Salary", "amount": 800000.0, "is_fixed": True},
                {"component_name": "HRA", "amount": 200000.0, "is_fixed": True},
                {"component_name": "Performance Bonus", "amount": 200000.0, "is_fixed": False},
            ],
        },
        headers=tpo_headers,
    )
    assert res.status_code == 201
    offer_data = res.json()["data"]
    assert offer_data["total_ctc"] == 1200000.0
    assert offer_data["offer_status"] == "ISSUED"
    assert offer_data["student_name"] == "Rahul Sharma"
    assert offer_data["roll_number"] == "2026CSE001"
    assert len(offer_data["package_components"]) == 3

    # 2. Duplicate offer prevention for same student in drive
    res_dup = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud1"].id,
            "job_position_id": env["pos1"].id,
            "total_ctc": 1200000.0,
            "decision_deadline": deadline,
        },
        headers=tpo_headers,
    )
    assert res_dup.status_code == 409
    assert "already been issued" in res_dup.json()["error"]["message"]


@pytest.mark.asyncio
async def test_student_accept_offer_lifecycle_and_placement_status_update(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud1_user"].email, env["inst"].subdomain)

    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # 1. Issue offer
    issue_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud1"].id,
            "job_position_id": env["pos1"].id,
            "total_ctc": 1200000.0,
            "decision_deadline": deadline,
            "expected_joining_date": "2026-07-01",
        },
        headers=tpo_headers,
    )
    offer_id = issue_res.json()["data"]["id"]

    # 2. Student views offer in /offers/me
    my_offers_res = await client.get("/api/v1/offers/me", headers=rahul_headers)
    assert my_offers_res.status_code == 200
    my_offers = my_offers_res.json()["data"]
    assert len(my_offers) == 1
    assert my_offers[0]["id"] == offer_id
    assert my_offers[0]["offer_status"] == "ISSUED"

    # 3. Student accepts offer
    accept_res = await client.post(
        f"/api/v1/offers/{offer_id}/accept",
        json={"notes": "Delighted to accept the SDE offer at Apex Tech!"},
        headers=rahul_headers,
    )
    assert accept_res.status_code == 200
    acc_data = accept_res.json()["data"]
    assert acc_data["offer_status"] == "ACCEPTED"
    assert acc_data["student_decision_at"] is not None
    assert acc_data["joining_record"]["status"] == "AWAITING_ONBOARDING"

    # 4. Check Placement Policy Status: student is now PLACED
    check_status_res = await client.get(
        f"/api/v1/policies/students/{env['stud1'].id}/status",
        headers=tpo_headers,
    )
    assert check_status_res.status_code == 200
    st_data = check_status_res.json()["data"]
    assert st_data["current_status"] == "PLACED"
    assert st_data["total_offers_count"] == 1
    assert float(st_data["current_highest_ctc"]) == 1200000.0


@pytest.mark.asyncio
async def test_student_decline_offer_lifecycle(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    priya_headers = await get_auth_headers_for(client, env["stud2_user"].email, env["inst"].subdomain)

    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # 1. Issue offer to Priya
    issue_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud2"].id,
            "job_position_id": env["pos2"].id,
            "total_ctc": 800000.0,
            "decision_deadline": deadline,
        },
        headers=tpo_headers,
    )
    offer_id = issue_res.json()["data"]["id"]

    # 2. Priya declines offer
    decline_res = await client.post(
        f"/api/v1/offers/{offer_id}/decline",
        json={"reason": "Pursuing master's degree in Artificial Intelligence at IISc."},
        headers=priya_headers,
    )
    assert decline_res.status_code == 200
    dec_data = decline_res.json()["data"]
    assert dec_data["offer_status"] == "DECLINED"
    assert "IISc" in dec_data["student_decision_notes"]


@pytest.mark.asyncio
async def test_expired_offer_decision_handling(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    amit_headers = await get_auth_headers_for(client, env["stud3_user"].email, env["inst"].subdomain)

    past_deadline = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()

    # 1. Issue offer with past deadline
    issue_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud3"].id,
            "job_position_id": env["pos2"].id,
            "total_ctc": 800000.0,
            "decision_deadline": past_deadline,
        },
        headers=tpo_headers,
    )
    offer_id = issue_res.json()["data"]["id"]

    # 2. Student attempts to accept after deadline
    accept_res = await client.post(
        f"/api/v1/offers/{offer_id}/accept",
        json={},
        headers=amit_headers,
    )
    assert accept_res.status_code == 400
    assert "expired" in accept_res.json()["error"]["message"]


@pytest.mark.asyncio
async def test_revoke_offer_workflow_and_placement_rollback(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    amit_headers = await get_auth_headers_for(client, env["stud3_user"].email, env["inst"].subdomain)

    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # 1. Issue and accept offer for Amit
    issue_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud3"].id,
            "job_position_id": env["pos2"].id,
            "total_ctc": 800000.0,
            "decision_deadline": deadline,
        },
        headers=tpo_headers,
    )
    offer_id = issue_res.json()["data"]["id"]

    await client.post(f"/api/v1/offers/{offer_id}/accept", json={}, headers=amit_headers)

    # 2. Revoke offer
    revoke_res = await client.post(
        f"/api/v1/offers/{offer_id}/revoke",
        json={"reason": "Business restructuring and project cancellation."},
        headers=tpo_headers,
    )
    assert revoke_res.status_code == 200
    rev_data = revoke_res.json()["data"]
    assert rev_data["offer_status"] == "REVOKED"
    assert "restructuring" in rev_data["revocation_reason"]
    assert rev_data["joining_record"]["status"] == "OFFER_REVOKED_BY_COMPANY"

    # 3. Placement status rolled back to UNPLACED
    st_res = await client.get(
        f"/api/v1/policies/students/{env['stud3'].id}/status",
        headers=tpo_headers,
    )
    assert st_res.status_code == 200
    assert st_res.json()["data"]["current_status"] == "UNPLACED"


@pytest.mark.asyncio
async def test_offer_document_upload_and_verification(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud1_user"].email, env["inst"].subdomain)

    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    issue_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud1"].id,
            "job_position_id": env["pos1"].id,
            "total_ctc": 1200000.0,
            "decision_deadline": deadline,
        },
        headers=tpo_headers,
    )
    offer_id = issue_res.json()["data"]["id"]
    await client.post(f"/api/v1/offers/{offer_id}/accept", json={}, headers=rahul_headers)

    # 1. TPO uploads Official Offer Letter
    pdf_content = b"%PDF-1.4 official offer letter content"
    tpo_upload_res = await client.post(
        f"/api/v1/offers/{offer_id}/documents",
        data={"document_type": "OFFICIAL_OFFER_LETTER"},
        files={"file": ("Apex_Offer_Letter.pdf", io.BytesIO(pdf_content), "application/pdf")},
        headers=tpo_headers,
    )
    assert tpo_upload_res.status_code == 200
    assert tpo_upload_res.json()["data"]["document_type"] == "OFFICIAL_OFFER_LETTER"

    # 2. Student uploads Signed Acceptance proof
    signed_pdf = b"%PDF-1.4 signed acceptance copy"
    stud_upload_res = await client.post(
        f"/api/v1/offers/{offer_id}/documents",
        data={"document_type": "SIGNED_ACCEPTANCE"},
        files={"file": ("Rahul_Signed_Acceptance.pdf", io.BytesIO(signed_pdf), "application/pdf")},
        headers=rahul_headers,
    )
    assert stud_upload_res.status_code == 200
    doc_id = stud_upload_res.json()["data"]["id"]
    assert stud_upload_res.json()["data"]["is_verified"] is False

    # 3. TPO verifies student's signed document
    verify_res = await client.put(
        f"/api/v1/offers/documents/{doc_id}/verify",
        headers=tpo_headers,
    )
    assert verify_res.status_code == 200
    ver_data = verify_res.json()["data"]
    assert ver_data["is_verified"] is True
    assert ver_data["verified_by_name"] == "SIT Placement Officer"


@pytest.mark.asyncio
async def test_joining_tracker_board_and_status_update(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud1_user"].email, env["inst"].subdomain)

    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    issue_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud1"].id,
            "job_position_id": env["pos1"].id,
            "total_ctc": 1200000.0,
            "decision_deadline": deadline,
            "expected_joining_date": "2026-07-15",
        },
        headers=tpo_headers,
    )
    offer_id = issue_res.json()["data"]["id"]
    await client.post(f"/api/v1/offers/{offer_id}/accept", json={}, headers=rahul_headers)

    # 1. Fetch Joining Tracker Board
    tracker_res = await client.get("/api/v1/offers/joining-tracker", headers=tpo_headers)
    assert tracker_res.status_code == 200
    items = tracker_res.json()["data"]
    assert len(items) >= 1
    target = next((item for item in items if item["offer_id"] == offer_id), None)
    assert target is not None
    assert target["student_name"] == "Rahul Sharma"
    assert target["joining_status"] == "AWAITING_ONBOARDING"
    assert target["expected_joining_date"] == "2026-07-15"

    # 2. Update Joining Status to JOINED
    update_res = await client.put(
        f"/api/v1/offers/{offer_id}/joining-status",
        json={
            "status": "JOINED",
            "actual_joining_date": "2026-07-15",
            "confirmation_notes": "Student verified in Bengaluru campus and badges issued.",
        },
        headers=tpo_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["data"]["status"] == "JOINED"
    assert update_res.json()["data"]["actual_joining_date"] == "2026-07-15"


@pytest.mark.asyncio
async def test_recruiter_drive_scoping_for_offers(
    client: AsyncClient,
    setup_offers_test_environment: dict,
):
    env = setup_offers_test_environment
    recruiter_assigned_headers = await get_auth_headers_for(
        client, env["recruiter_assigned"].email, env["inst"].subdomain
    )
    recruiter_unassigned_headers = await get_auth_headers_for(
        client, env["recruiter_unassigned"].email, env["inst"].subdomain
    )

    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # 1. Assigned recruiter can issue offer
    assigned_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud2"].id,
            "job_position_id": env["pos2"].id,
            "total_ctc": 800000.0,
            "decision_deadline": deadline,
        },
        headers=recruiter_assigned_headers,
    )
    assert assigned_res.status_code == 201

    # 2. Unassigned recruiter is blocked with 403
    unassigned_res = await client.post(
        f"/api/v1/drives/{env['drive'].id}/offers",
        json={
            "student_id": env["stud3"].id,
            "job_position_id": env["pos2"].id,
            "total_ctc": 800000.0,
            "decision_deadline": deadline,
        },
        headers=recruiter_unassigned_headers,
    )
    assert unassigned_res.status_code == 403
    assert "not assigned" in unassigned_res.json()["error"]["message"]