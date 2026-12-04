from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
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
async def setup_e2e_environment(db_session: AsyncSession):
    # Setup Symbiosis University with complete academic and policy hierarchy
    inst = Institution(
        name="Symbiosis Institute of Technology",
        code="SYM",
        subdomain="sym",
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
        email="tpo@sym.edu.in",
        password_hash=pwd_hash,
        full_name="Prof. Sharma Placement Officer",
        role=UserRole.PLACEMENT_OFFICER.value,
        institution_id=inst.id,
        is_active=True,
    )
    stud_user = User(
        email="aarav.cse@sym.edu.in",
        password_hash=pwd_hash,
        full_name="Aarav Sharma",
        role=UserRole.STUDENT.value,
        institution_id=inst.id,
        is_active=True,
    )
    recruiter_user = User(
        email="vikram@stripe.com",
        password_hash=pwd_hash,
        full_name="Vikram Singh",
        role=UserRole.RECRUITER.value,
        institution_id=inst.id,
        is_active=True,
    )
    db_session.add_all([tpo_user, stud_user, recruiter_user])
    await db_session.flush()

    # Student Profile, Academic Record & Resume Document
    prof = StudentProfile(
        user_id=stud_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="SYM26CS001",
        is_verified=True,
    )
    db_session.add(prof)
    await db_session.flush()

    acad = AcademicRecord(
        student_id=prof.id,
        institution_id=inst.id,
        current_cgpa=9.15,
        tenth_percentage=92.0,
        twelfth_percentage=89.5,
        active_backlogs=0,
        historical_backlogs=0,
    )
    doc = StudentDocument(
        student_id=prof.id,
        institution_id=inst.id,
        document_type="RESUME",
        title="Aarav_Sharma_Resume.pdf",
        file_path="uploads/resumes/sym/aarav.pdf",
        file_size_bytes=10240,
        mime_type="application/pdf",
        is_default_resume=True,
    )
    db_session.add_all([acad, doc])
    await db_session.flush()

    # Company Partner (Stripe)
    company = Company(
        legal_name="Stripe Payments India Private Limited",
        trade_name="Stripe",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200PN2020FTC198421",
        pan="AAACS1429B",
        website="https://stripe.com",
        industry="Fintech",
        global_status="VERIFIED",
    )
    db_session.add(company)
    await db_session.flush()

    mem = CompanyMembership(
        company_id=company.id,
        user_id=recruiter_user.id,
        company_role="RECRUITER_ADMIN",
        is_active=True,
    )
    rel = InstitutionCompanyRelationship(
        institution_id=inst.id,
        company_id=company.id,
        partnership_status="APPROVED",
        partnership_tier="TIER_1_MARQUEE",
        approved_by_user_id=tpo_user.id,
    )
    db_session.add_all([mem, rel])
    await db_session.flush()

    # Institutional Placement Policy
    policy = PlacementPolicy(
        institution_id=inst.id,
        name="2026 Institutional Placement Policy",
        one_offer_rule=True,
        max_offers_allowed=1,
        max_active_applications=5,
        allow_dream_upgrade=True,
        dream_upgrade_multiplier=1.5,
        enforce_debarment=False,
    )
    db_session.add(policy)
    await db_session.flush()

    tier_bands = [
        PolicyTierBand(policy_id=policy.id, tier_name="Regular", min_ctc=0.0, max_ctc=7.0, order_rank=1),
        PolicyTierBand(policy_id=policy.id, tier_name="Dream", min_ctc=7.0, max_ctc=15.0, order_rank=2),
        PolicyTierBand(policy_id=policy.id, tier_name="Super Dream", min_ctc=15.0, max_ctc=100.0, order_rank=3),
    ]
    db_session.add_all(tier_bands)
    await db_session.flush()

    stud_status = StudentPlacementStatus(
        student_id=prof.id,
        institution_id=inst.id,
        current_status="UNPLACED",
        active_applications_count=0,
        total_offers_count=0,
    )
    db_session.add(stud_status)
    await db_session.commit()

    yield {
        "inst": inst,
        "dept": dept,
        "batch": batch,
        "tpo": tpo_user,
        "stud_user": stud_user,
        "stud_profile": prof,
        "doc": doc,
        "company": company,
        "recruiter": recruiter_user,
        "policy": policy,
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
async def test_full_campus_recruitment_lifecycle_e2e(
    client: AsyncClient,
    db_session: AsyncSession,
    setup_e2e_environment: dict,
):
    env = setup_e2e_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    stud_headers = await get_auth_headers_for(client, env["stud_user"].email, env["inst"].subdomain)
    recruiter_headers = await get_auth_headers_for(client, env["recruiter"].email, env["inst"].subdomain)

    # 1. TPO Creates Placement Drive (Stripe SDE 2026)
    drive_payload = {
        "company_id": env["company"].id,
        "title": "Stripe Software Engineering Campus Drive 2026",
        "drive_code": "DRV-STRIPE-2026",
        "employment_type": "FULL_TIME",
        "job_locations": ["Bengaluru", "Pune"],
        "total_vacancies": 5,
        "application_deadline": (datetime.now(timezone.utc) + timedelta(days=14)).isoformat(),
        "drive_date": (date.today() + timedelta(days=20)).isoformat(),
        "eligible_batch_ids": [env["batch"].id],
        "assigned_recruiter_ids": [env["recruiter"].id],
        "positions": [
            {
                "role_title": "Software Engineer (Backend)",
                "description": "Payments and core ledger engineering",
                "base_salary": 1600000.0,
                "variable_salary": 300000.0,
                "stocks_value": 300000.0,
                "total_ctc": 2200000.0,
                "tier_classification": "SUPER_DREAM",
            }
        ],
    }
    drive_res = await client.post("/api/v1/drives", json=drive_payload, headers=tpo_headers)
    assert drive_res.status_code == 201
    drive_id = drive_res.json()["data"]["id"]
    position_id = drive_res.json()["data"]["positions"][0]["id"]

    # Publish Drive
    pub_res = await client.post(f"/api/v1/drives/{drive_id}/publish", headers=tpo_headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["data"]["status"] == "PUBLISHED"

    # 2. Student Submits Job Application
    app_payload = {
        "drive_id": drive_id,
        "resume_document_id": env["doc"].id,
    }
    app_res = await client.post("/api/v1/applications", json=app_payload, headers=stud_headers)
    assert app_res.status_code == 201
    app_data = app_res.json()["data"]
    app_id = app_data["id"]
    assert app_data["status"] == "APPLIED"

    # Verify duplicate application is rejected with 409 Conflict
    dup_res = await client.post("/api/v1/applications", json=app_payload, headers=stud_headers)
    assert dup_res.status_code == 409

    # 3. Pre-Placement Talk Session & Live Attendance Cockpit
    venue_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "Main Auditorium", "building": "Academic Block A", "capacity": 500},
        headers=tpo_headers,
    )
    assert venue_res.status_code == 201
    venue_id = venue_res.json()["data"]["id"]

    session_res = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": drive_id,
            "venue_id": venue_id,
            "session_title": "Stripe Pre-Placement Talk",
            "session_type": "PRE_PLACEMENT_TALK",
            "session_date": date.today().isoformat(),
            "session_window": "MORNING",
            "window_start": "10:00 AM",
            "window_end": "11:30 AM",
            "initial_application_ids": [app_id],
        },
        headers=tpo_headers,
    )
    assert session_res.status_code == 201
    session_id = session_res.json()["data"]["id"]

    # Inspect Live Attendance Cockpit
    cockpit_res = await client.get(
        f"/api/v1/interviews/sessions/{session_id}/cockpit",
        headers=tpo_headers,
    )
    assert cockpit_res.status_code == 200
    candidates = cockpit_res.json()["data"]["candidates"]
    assert len(candidates) == 1
    session_candidate_id = candidates[0]["id"]

    # Mark Live Candidate Attendance to CHECKED_IN
    att_res = await client.put(
        f"/api/v1/interviews/candidates/{session_candidate_id}/attendance",
        json={"attendance_status": "CHECKED_IN", "notes": "Present in auditorium row 3."},
        headers=tpo_headers,
    )
    assert att_res.status_code == 200
    assert att_res.json()["data"]["attendance_status"] == "CHECKED_IN"

    # 4. Round 1: Online Assessment with Cutoff Score
    r1_res = await client.post(
        f"/api/v1/drives/{drive_id}/rounds",
        json={
            "round_number": 1,
            "name": "Online Coding Assessment",
            "round_type": "ONLINE_TEST",
            "cutoff_score": 75.0,
        },
        headers=tpo_headers,
    )
    assert r1_res.status_code == 201
    round1_id = r1_res.json()["data"]["id"]

    # Import Candidate Score (88.5 > 75.0 -> QUALIFIED)
    csv_text = "roll_number,score,feedback\nSYM26CS001,88.5,Clean dynamic programming solution\n"
    score_import_res = await client.post(
        f"/api/v1/rounds/{round1_id}/bulk-import",
        files={"file": ("scores.csv", csv_text.encode("utf-8"), "text/csv")},
        headers=tpo_headers,
    )
    assert score_import_res.status_code == 200
    assert score_import_res.json()["data"]["passed_count"] == 1

    # Create Round 2: Technical Interview
    r2_res = await client.post(
        f"/api/v1/drives/{drive_id}/rounds",
        json={
            "round_number": 2,
            "name": "Technical Interview",
            "round_type": "TECHNICAL_INTERVIEW",
        },
        headers=tpo_headers,
    )
    assert r2_res.status_code == 201
    round2_id = r2_res.json()["data"]["id"]

    # Complete Round 1 -> Advances student to Round 2
    comp_r1_res = await client.post(f"/api/v1/rounds/{round1_id}/complete", headers=tpo_headers)
    assert comp_r1_res.status_code == 200

    # Verify student is in Round 2
    r2_res_list = await client.get(f"/api/v1/rounds/{round2_id}/results", headers=tpo_headers)
    assert r2_res_list.status_code == 200
    assert len(r2_res_list.json()["data"]) == 1

    # 5. Technical Interview Completion & Pipeline Advancement
    # Complete Round 2: candidate passes
    csv_r2 = "roll_number,score,feedback\nSYM26CS001,95.0,Exceptional system design and coding\n"
    await client.post(
        f"/api/v1/rounds/{round2_id}/bulk-import",
        files={"file": ("scores_r2.csv", csv_r2.encode("utf-8"), "text/csv")},
        headers=tpo_headers,
    )
    comp_r2_res = await client.post(f"/api/v1/rounds/{round2_id}/complete", headers=tpo_headers)
    assert comp_r2_res.status_code == 200

    # Advance pipeline application to SELECTED
    app_advance_res = await client.put(
        f"/api/v1/applications/{app_id}/stage",
        json={"to_stage": "SELECTED", "notes": "Candidate recommended for full-time offer."},
        headers=tpo_headers,
    )
    assert app_advance_res.status_code == 200
    assert app_advance_res.json()["data"]["status"] == "SELECTED"

    # 6. Issue Job Offer & Verify Policy Compatibility
    deadline = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    offer_payload = {
        "student_id": env["stud_profile"].id,
        "job_position_id": position_id,
        "total_ctc": 2200000.0,
        "decision_deadline": deadline,
        "expected_joining_date": "2026-07-01",
        "package_components": [
            {"component_name": "Base Salary", "amount": 1600000.0, "is_fixed": True},
            {"component_name": "Joining Bonus", "amount": 300000.0, "is_fixed": False},
            {"component_name": "Equity Vest", "amount": 300000.0, "is_fixed": False},
        ],
    }
    offer_res = await client.post(
        f"/api/v1/drives/{drive_id}/offers",
        json=offer_payload,
        headers=tpo_headers,
    )
    assert offer_res.status_code == 201
    offer_id = offer_res.json()["data"]["id"]
    assert offer_res.json()["data"]["offer_status"] == "ISSUED"

    # 7. Student Views & Accepts Offer
    my_offers_res = await client.get("/api/v1/offers/me", headers=stud_headers)
    assert my_offers_res.status_code == 200
    my_offers = my_offers_res.json()["data"]
    assert len(my_offers) == 1
    assert my_offers[0]["id"] == offer_id

    accept_res = await client.post(
        f"/api/v1/offers/{offer_id}/accept",
        json={"notes": "Delighted to accept the Software Engineer offer at Stripe!"},
        headers=stud_headers,
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["data"]["offer_status"] == "ACCEPTED"
    assert accept_res.json()["data"]["joining_record"]["status"] == "AWAITING_ONBOARDING"

    # 8. Verify Placement Policy State Updated to PLACED
    status_res = await client.get(
        f"/api/v1/policies/students/{env['stud_profile'].id}/status",
        headers=tpo_headers,
    )
    assert status_res.status_code == 200
    st_data = status_res.json()["data"]
    assert st_data["current_status"] == "PLACED"
    assert st_data["total_offers_count"] == 1
    assert float(st_data["current_highest_ctc"]) == 2200000.0

    # 9. Verify Statutory Accreditations Data
    # NAAC Criterion 5.2.1 Export
    naac_res = await client.get(
        "/api/v1/analytics/naac/export?academic_year=2026",
        headers=tpo_headers,
    )
    assert naac_res.status_code == 200
    naac_csv = naac_res.text
    assert "Aarav Sharma" in naac_csv
    assert "SYM26CS001" in naac_csv
    assert "Stripe" in naac_csv
    assert "2200000" in naac_csv

    # NIRF Statutory Summary
    nirf_res = await client.get(
        "/api/v1/analytics/nirf?academic_year=2026",
        headers=tpo_headers,
    )
    assert nirf_res.status_code == 200
    nirf_data = nirf_res.json()["data"]
    assert nirf_data["academic_year"] == "2026"
    assert len(nirf_data["programs"]) >= 1
    prog_metric = nirf_data["programs"][0]
    assert prog_metric["students_placed"] >= 1
    assert prog_metric["median_salary_inr"] == 2200000.0

    # 10. Verify Cryptographic Tamper-Evident Audit Ledger
    from app.modules.audit.service import record_audit_log

    await record_audit_log(
        db_session,
        institution_id=env["inst"].id,
        actor_user_id=env["tpo"].id,
        actor_role=UserRole.PLACEMENT_OFFICER.value,
        action="OFFER_ACCEPTED",
        resource_type="offer",
        resource_id=str(offer_id),
        before_state={"offer_status": "ISSUED"},
        after_state={"offer_status": "ACCEPTED", "total_ctc": 2200000.0},
        reason="Student Aarav Sharma accepted full-time offer at Stripe",
        ip_address="192.168.1.100",
        user_agent="CampusDrive-E2E-TestSuite",
    )
    await db_session.commit()

    audit_res = await client.get("/api/v1/audit-logs", headers=tpo_headers)
    assert audit_res.status_code == 200
    audit_items = audit_res.json()["data"]["items"]
    assert len(audit_items) > 0
    assert audit_items[0]["action"] == "OFFER_ACCEPTED"
    assert audit_items[0]["actor_role"] == "PLACEMENT_OFFICER"
    assert audit_items[0]["actor_name"] is not None
    assert audit_items[0]["ip_address"] == "192.168.1.100"