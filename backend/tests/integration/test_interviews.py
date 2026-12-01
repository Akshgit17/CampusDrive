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
from app.modules.interviews.models import (
    InterviewCandidate,
    InterviewPanelist,
    InterviewSession,
    InterviewVenue,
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
async def setup_interview_test_environment(db_session: AsyncSession):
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

    # Student Profiles
    prof1 = StudentProfile(
        user_id=stud1_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="2026CSE001",
        is_verified=True,
    )
    prof2 = StudentProfile(
        user_id=stud2_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="2026CSE002",
        is_verified=True,
    )
    prof3 = StudentProfile(
        user_id=stud3_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number="2026CSE003",
        is_verified=True,
    )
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

    # Company
    company = Company(
        legal_name="Apex Global Technologies",
        business_type="PRIVATE_LIMITED",
        registration_number="U72200KA2021PTC111222",
        website="https://apexglobal.tech",
        industry="Technology",
        global_status="VERIFIED",
    )
    company2 = Company(
        legal_name="Infosys Technologies Ltd",
        business_type="PUBLIC_LIMITED",
        registration_number="L85110KA1981PLC013115",
        website="https://infosys.com",
        industry="IT Services",
        global_status="VERIFIED",
    )
    db_session.add_all([company, company2])
    await db_session.flush()

    mem1 = CompanyMembership(company_id=company.id, user_id=recruiter_assigned.id, company_role="RECRUITER_MEMBER", is_active=True)
    mem2 = CompanyMembership(company_id=company.id, user_id=recruiter_unassigned.id, company_role="RECRUITER_MEMBER", is_active=True)
    rel = InstitutionCompanyRelationship(institution_id=inst.id, company_id=company.id, partnership_status="APPROVED", approved_by_user_id=tpo_user.id)
    rel2 = InstitutionCompanyRelationship(institution_id=inst.id, company_id=company2.id, partnership_status="APPROVED", approved_by_user_id=tpo_user.id)
    db_session.add_all([mem1, mem2, rel, rel2])
    await db_session.flush()

    # Drive 1: Apex SDE Drive 2026
    drive1 = PlacementDrive(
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
    # Drive 2: Infosys Specialist Drive 2026
    drive2 = PlacementDrive(
        institution_id=inst.id,
        company_id=company2.id,
        title="Infosys Specialist 2026",
        drive_code="DRV-INFY-01",
        status="PUBLISHED",
        employment_type="FULL_TIME",
        job_locations=["Mysuru"],
        application_deadline=datetime.now(timezone.utc) + timedelta(days=14),
        created_by_user_id=tpo_user.id,
    )
    db_session.add_all([drive1, drive2])
    await db_session.flush()

    rec_link = DriveRecruiter(drive_id=drive1.id, recruiter_user_id=recruiter_assigned.id)
    db_session.add(rec_link)
    await db_session.flush()

    # Rounds for Drive 1
    round1 = RecruitmentRound(
        drive_id=drive1.id,
        round_number=1,
        name="Pre-Placement Talk & Overview",
        round_type="PRE_PLACEMENT_TALK",
        cutoff_score=None,
    )
    round2 = RecruitmentRound(
        drive_id=drive1.id,
        round_number=2,
        name="Technical Interview",
        round_type="TECHNICAL_INTERVIEW",
        cutoff_score=60.0,
    )
    db_session.add_all([round1, round2])
    await db_session.flush()

    # Applications for Drive 1
    app1 = Application(drive_id=drive1.id, student_id=prof1.id, resume_document_id=doc1.id, status="APPLIED")
    app2 = Application(drive_id=drive1.id, student_id=prof2.id, resume_document_id=doc2.id, status="APPLIED")
    app3 = Application(drive_id=drive1.id, student_id=prof3.id, resume_document_id=doc3.id, status="APPLIED")
    # Application for Drive 2 (Rahul also applied to Drive 2)
    app_d2 = Application(drive_id=drive2.id, student_id=prof1.id, resume_document_id=doc1.id, status="APPLIED")
    db_session.add_all([app1, app2, app3, app_d2])
    await db_session.flush()

    # Candidate Round Results for Round 1
    r_res1 = CandidateRoundResult(round_id=round1.id, application_id=app1.id, result_status="PENDING")
    r_res2 = CandidateRoundResult(round_id=round1.id, application_id=app2.id, result_status="PENDING")
    r_res3 = CandidateRoundResult(round_id=round1.id, application_id=app3.id, result_status="PENDING")
    db_session.add_all([r_res1, r_res2, r_res3])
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
        "drive1": drive1,
        "drive2": drive2,
        "round1": round1,
        "round2": round2,
        "app1": app1,
        "app2": app2,
        "app3": app3,
        "app_d2": app_d2,
    }

    # Teardown
    await db_session.execute(delete(InterviewCandidate))
    await db_session.execute(delete(InterviewPanelist))
    await db_session.execute(delete(InterviewSession))
    await db_session.execute(delete(InterviewVenue))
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
async def test_interview_venue_management(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    # 1. Create venue: Main Auditorium
    res = await client.post(
        "/api/v1/interviews/venues",
        json={
            "name": "Main Auditorium",
            "building": "Administrative Block",
            "capacity": 500,
        },
        headers=tpo_headers,
    )
    assert res.status_code == 201
    aud_id = res.json()["data"]["id"]
    assert res.json()["data"]["name"] == "Main Auditorium"
    assert res.json()["data"]["capacity"] == 500

    # 2. Create venue: Interview Lab 1
    res2 = await client.post(
        "/api/v1/interviews/venues",
        json={
            "name": "Interview Lab 1",
            "building": "Computing Block",
            "capacity": 8,
        },
        headers=tpo_headers,
    )
    assert res2.status_code == 201
    lab_id = res2.json()["data"]["id"]

    # 3. Duplicate venue name rejection within institution
    res_dup = await client.post(
        "/api/v1/interviews/venues",
        json={
            "name": "Main Auditorium",
            "building": "Administrative Block",
            "capacity": 300,
        },
        headers=tpo_headers,
    )
    assert res_dup.status_code == 409
    assert "already exists" in res_dup.json()["error"]["message"]

    # 4. List venues
    list_res = await client.get("/api/v1/interviews/venues", headers=tpo_headers)
    assert list_res.status_code == 200
    venues = list_res.json()["data"]
    assert len(venues) == 2

    # 5. Update venue
    up_res = await client.put(
        f"/api/v1/interviews/venues/{aud_id}",
        json={"capacity": 600, "building": "Main Central Block"},
        headers=tpo_headers,
    )
    assert up_res.status_code == 200
    assert up_res.json()["data"]["capacity"] == 600
    assert up_res.json()["data"]["building"] == "Main Central Block"


@pytest.mark.asyncio
async def test_recruitment_sessions_creation_across_processes(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    # 1. Create Venue first
    v_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "Auditorium Hall", "building": "Block A", "capacity": 400},
        headers=tpo_headers,
    )
    venue_id = v_res.json()["data"]["id"]

    # 2. Create Pre-Placement Talk session with all 3 candidates
    ppt_res = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "round_id": env["round1"].id,
            "venue_id": venue_id,
            "session_title": "Apex Pre-Placement Talk & Corporate Overview",
            "session_type": "PRE_PLACEMENT_TALK",
            "session_date": "2026-12-01",
            "session_window": "MORNING",
            "window_start": "09:30 AM",
            "window_end": "11:30 AM",
            "interview_mode": "IN_PERSON",
            "instructions": "All registered students must be seated 15 minutes before the session starts.",
            "initial_application_ids": [env["app1"].id, env["app2"].id, env["app3"].id],
        },
        headers=tpo_headers,
    )
    assert ppt_res.status_code == 201
    ppt_data = ppt_res.json()["data"]
    assert ppt_data["session_type"] == "PRE_PLACEMENT_TALK"
    assert ppt_data["session_window"] == "MORNING"
    assert ppt_data["total_candidates"] == 3
    assert ppt_data["scheduled_count"] == 3
    assert ppt_data["checked_in_count"] == 0

    # 3. Create Technical Interview session with panelists
    tech_res = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "round_id": env["round2"].id,
            "venue_id": venue_id,
            "session_title": "Apex Technical Interview - Slot 1",
            "session_type": "TECHNICAL_INTERVIEW",
            "session_date": "2026-12-02",
            "session_window": "AFTERNOON",
            "window_start": "02:00 PM",
            "window_end": "06:00 PM",
            "interview_mode": "IN_PERSON",
            "panelists": [
                {
                    "panelist_name": "Dave Technical Lead",
                    "panelist_email": "dave@apexcorp.com",
                    "role_description": "Principal Cloud Architect",
                }
            ],
        },
        headers=tpo_headers,
    )
    assert tech_res.status_code == 201
    tech_session_id = tech_res.json()["data"]["id"]
    assert tech_res.json()["data"]["total_candidates"] == 0

    # 4. Add candidate Rahul to Technical Interview session
    add_cand_res = await client.post(
        f"/api/v1/interviews/sessions/{tech_session_id}/candidates",
        json={"application_ids": [env["app1"].id]},
        headers=tpo_headers,
    )
    assert add_cand_res.status_code == 200
    assert add_cand_res.json()["data"]["added_count"] == 1


@pytest.mark.asyncio
async def test_live_attendance_marking_cockpit_lifecycle(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    # 1. Create venue & Technical Interview session with 1 candidate
    v_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "Interview Room 3", "building": "CSE Department", "capacity": 5},
        headers=tpo_headers,
    )
    venue_id = v_res.json()["data"]["id"]

    sess_res = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "round_id": env["round2"].id,
            "venue_id": venue_id,
            "session_title": "Apex Technical Interview Panel B",
            "session_type": "TECHNICAL_INTERVIEW",
            "session_date": "2026-12-05",
            "session_window": "MORNING",
            "initial_application_ids": [env["app1"].id],
        },
        headers=tpo_headers,
    )
    session_id = sess_res.json()["data"]["id"]

    # 2. Get Live Attendance Cockpit
    cockpit_res = await client.get(
        f"/api/v1/interviews/sessions/{session_id}/cockpit",
        headers=tpo_headers,
    )
    assert cockpit_res.status_code == 200
    cockpit = cockpit_res.json()["data"]
    stats = cockpit["stats"]
    assert stats["total_candidates"] == 1
    assert stats["scheduled_count"] == 1
    assert stats["checked_in_count"] == 0
    assert stats["in_interview_count"] == 0
    assert stats["completed_count"] == 0
    assert stats["absent_count"] == 0

    candidates = cockpit["candidates"]
    assert len(candidates) == 1
    cand = candidates[0]
    assert cand["student_name"] == "Rahul Sharma"
    assert cand["roll_number"] == "2026CSE001"
    assert cand["attendance_status"] == "SCHEDULED"
    assert cand["checked_in_at"] is None
    cand_id = cand["id"]

    # 3. 1-Click Update: Mark CHECKED_IN
    checkin_res = await client.put(
        f"/api/v1/interviews/candidates/{cand_id}/attendance",
        json={"attendance_status": "CHECKED_IN"},
        headers=tpo_headers,
    )
    assert checkin_res.status_code == 200
    cand_updated = checkin_res.json()["data"]
    assert cand_updated["attendance_status"] == "CHECKED_IN"
    assert cand_updated["checked_in_at"] is not None

    # 4. 1-Click Update: Mark IN_INTERVIEW
    in_interview_res = await client.put(
        f"/api/v1/interviews/candidates/{cand_id}/attendance",
        json={"attendance_status": "IN_INTERVIEW"},
        headers=tpo_headers,
    )
    assert in_interview_res.status_code == 200
    assert in_interview_res.json()["data"]["attendance_status"] == "IN_INTERVIEW"
    assert in_interview_res.json()["data"]["interview_started_at"] is not None

    # 5. 1-Click Update: Mark COMPLETED with notes
    complete_res = await client.put(
        f"/api/v1/interviews/candidates/{cand_id}/attendance",
        json={
            "attendance_status": "COMPLETED",
            "notes": "Excellent performance in System Design and problem solving.",
        },
        headers=tpo_headers,
    )
    assert complete_res.status_code == 200
    cand_final = complete_res.json()["data"]
    assert cand_final["attendance_status"] == "COMPLETED"
    assert cand_final["interview_completed_at"] is not None
    assert "System Design" in cand_final["notes"]

    # 6. Verify Cockpit reflecting real-time stats
    cockpit2_res = await client.get(
        f"/api/v1/interviews/sessions/{session_id}/cockpit",
        headers=tpo_headers,
    )
    cockpit2 = cockpit2_res.json()["data"]
    stats2 = cockpit2["stats"]
    assert stats2["total_candidates"] == 1
    assert stats2["completed_count"] == 1
    assert stats2["scheduled_count"] == 0
    assert stats2["checked_in_count"] == 0


@pytest.mark.asyncio
async def test_bulk_attendance_marking_for_pre_placement_talk(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    # 1. Create venue & PPT session with 3 candidates
    v_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "Convention Center", "capacity": 1000},
        headers=tpo_headers,
    )
    venue_id = v_res.json()["data"]["id"]

    sess_res = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "round_id": env["round1"].id,
            "venue_id": venue_id,
            "session_title": "Apex Mass Pre-Placement Talk",
            "session_type": "PRE_PLACEMENT_TALK",
            "session_date": "2026-12-03",
            "session_window": "FULL_DAY",
            "initial_application_ids": [env["app1"].id, env["app2"].id, env["app3"].id],
        },
        headers=tpo_headers,
    )
    session_id = sess_res.json()["data"]["id"]

    # Fetch candidate IDs from cockpit
    cockpit_res = await client.get(
        f"/api/v1/interviews/sessions/{session_id}/cockpit",
        headers=tpo_headers,
    )
    candidates = cockpit_res.json()["data"]["candidates"]
    assert len(candidates) == 3

    cand1_id = candidates[0]["id"]  # Rahul
    cand2_id = candidates[1]["id"]  # Priya
    cand3_id = candidates[2]["id"]  # Amit

    # 2. Bulk mark Rahul and Priya as CHECKED_IN
    bulk_checkin_res = await client.post(
        f"/api/v1/interviews/sessions/{session_id}/bulk-attendance",
        json={
            "candidate_ids": [cand1_id, cand2_id],
            "attendance_status": "CHECKED_IN",
            "notes": "Verified at Auditorium entrance.",
        },
        headers=tpo_headers,
    )
    assert bulk_checkin_res.status_code == 200
    assert bulk_checkin_res.json()["data"]["updated_count"] == 2

    # 3. Bulk mark Amit as ABSENT
    bulk_absent_res = await client.post(
        f"/api/v1/interviews/sessions/{session_id}/bulk-attendance",
        json={
            "candidate_ids": [cand3_id],
            "attendance_status": "ABSENT",
            "notes": "No-show at PPT.",
        },
        headers=tpo_headers,
    )
    assert bulk_absent_res.status_code == 200
    assert bulk_absent_res.json()["data"]["updated_count"] == 1

    # 4. Verify Live Cockpit Stats
    cockpit_after = (
        await client.get(
            f"/api/v1/interviews/sessions/{session_id}/cockpit",
            headers=tpo_headers,
        )
    ).json()["data"]
    stats = cockpit_after["stats"]
    assert stats["total_candidates"] == 3
    assert stats["checked_in_count"] == 2
    assert stats["absent_count"] == 1
    assert stats["scheduled_count"] == 0

    # 5. Check round result synchronization for ABSENT candidate Amit
    rnd_res = await client.get(
        f"/api/v1/rounds/{env['round1'].id}/results",
        headers=tpo_headers,
    )
    assert rnd_res.status_code == 200
    results = rnd_res.json()["data"]
    amit_res = next((r for r in results if r["roll_number"] == "2026CSE003"), None)
    assert amit_res is not None
    assert amit_res["result_status"] == "ABSENT"


@pytest.mark.asyncio
async def test_schedule_conflict_detection_engine(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    # 1. Create venue & session for Drive 1 on 2026-12-10 in MORNING window with Rahul
    v_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "Conference Hall B", "capacity": 50},
        headers=tpo_headers,
    )
    venue_id = v_res.json()["data"]["id"]

    await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "venue_id": venue_id,
            "session_title": "Apex Morning Assessment",
            "session_type": "ONLINE_TEST",
            "session_date": "2026-12-10",
            "session_window": "MORNING",
            "initial_application_ids": [env["app1"].id],
        },
        headers=tpo_headers,
    )

    # 2. Conflict Check: Rahul scheduled in another drive on same date and overlapping MORNING window
    conflict_check_1 = await client.post(
        "/api/v1/interviews/conflicts/check",
        json={
            "session_date": "2026-12-10",
            "session_window": "MORNING",
            "candidate_application_ids": [env["app_d2"].id],  # Rahul's app for Drive 2
        },
        headers=tpo_headers,
    )
    assert conflict_check_1.status_code == 200
    c_data_1 = conflict_check_1.json()["data"]
    assert c_data_1["has_conflict"] is True
    assert len(c_data_1["conflicts"]) == 1
    assert c_data_1["conflicts"][0]["conflict_type"] == "STUDENT_OVERLAP"
    assert c_data_1["conflicts"][0]["roll_number"] == "2026CSE001"

    # 3. Conflict Check: Venue overlap on same date and MORNING window
    conflict_check_venue = await client.post(
        "/api/v1/interviews/conflicts/check",
        json={
            "session_date": "2026-12-10",
            "session_window": "MORNING",
            "venue_id": venue_id,
        },
        headers=tpo_headers,
    )
    assert conflict_check_venue.status_code == 200
    c_data_v = conflict_check_venue.json()["data"]
    assert c_data_v["has_conflict"] is True
    assert c_data_v["conflicts"][0]["conflict_type"] == "VENUE_OVERLAP"

    # 4. Conflict Check: Non-overlapping window (AFTERNOON) -> No conflict
    conflict_check_ok = await client.post(
        "/api/v1/interviews/conflicts/check",
        json={
            "session_date": "2026-12-10",
            "session_window": "AFTERNOON",
            "candidate_application_ids": [env["app_d2"].id],
        },
        headers=tpo_headers,
    )
    assert conflict_check_ok.status_code == 200
    assert conflict_check_ok.json()["data"]["has_conflict"] is False
    assert len(conflict_check_ok.json()["data"]["conflicts"]) == 0


@pytest.mark.asyncio
async def test_student_personal_recruitment_schedule(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud1_user"].email, env["inst"].subdomain)

    # 1. Create venue & session with Rahul
    v_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "Placement Seminar Hall", "building": "Block B", "capacity": 200},
        headers=tpo_headers,
    )
    venue_id = v_res.json()["data"]["id"]

    await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "round_id": env["round1"].id,
            "venue_id": venue_id,
            "session_title": "Apex Pre-Placement Talk Interactive",
            "session_type": "PRE_PLACEMENT_TALK",
            "session_date": "2026-12-15",
            "session_window": "MORNING",
            "instructions": "Bring college ID card and laptop.",
            "initial_application_ids": [env["app1"].id],
        },
        headers=tpo_headers,
    )

    # 2. Student Rahul accesses his personalized schedule
    my_schedule_res = await client.get("/api/v1/interviews/my-schedule", headers=rahul_headers)
    assert my_schedule_res.status_code == 200
    schedule_items = my_schedule_res.json()["data"]
    assert len(schedule_items) >= 1

    item = next(
        (s for s in schedule_items if s["session_title"] == "Apex Pre-Placement Talk Interactive"),
        None,
    )
    assert item is not None
    assert item["company_name"] == "Apex Global Technologies"
    assert item["venue_name"] == "Placement Seminar Hall"
    assert item["session_type"] == "PRE_PLACEMENT_TALK"
    assert item["attendance_status"] == "SCHEDULED"
    assert item["instructions"] == "Bring college ID card and laptop."


@pytest.mark.asyncio
async def test_recruiter_drive_scoping_for_interviews(
    client: AsyncClient,
    setup_interview_test_environment: dict,
):
    env = setup_interview_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    recruiter_assigned_headers = await get_auth_headers_for(
        client, env["recruiter_assigned"].email, env["inst"].subdomain
    )
    recruiter_unassigned_headers = await get_auth_headers_for(
        client, env["recruiter_unassigned"].email, env["inst"].subdomain
    )

    # 1. Create venue & session for Drive 1
    v_res = await client.post(
        "/api/v1/interviews/venues",
        json={"name": "HR Cabin 1", "capacity": 4},
        headers=tpo_headers,
    )
    venue_id = v_res.json()["data"]["id"]

    sess_res = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "round_id": env["round2"].id,
            "venue_id": venue_id,
            "session_title": "Apex HR Round Slot",
            "session_type": "HR_INTERVIEW",
            "session_date": "2026-12-18",
            "session_window": "AFTERNOON",
            "initial_application_ids": [env["app1"].id],
        },
        headers=tpo_headers,
    )
    session_id = sess_res.json()["data"]["id"]

    # 2. Assigned Recruiter can access cockpit
    assigned_cockpit = await client.get(
        f"/api/v1/interviews/sessions/{session_id}/cockpit",
        headers=recruiter_assigned_headers,
    )
    assert assigned_cockpit.status_code == 200
    assert assigned_cockpit.json()["data"]["session"]["session_title"] == "Apex HR Round Slot"

    # 3. Unassigned Recruiter is blocked with 403 Forbidden
    unassigned_cockpit = await client.get(
        f"/api/v1/interviews/sessions/{session_id}/cockpit",
        headers=recruiter_unassigned_headers,
    )
    assert unassigned_cockpit.status_code == 403
    assert "not assigned" in unassigned_cockpit.json()["error"]["message"]

    # 4. Unassigned Recruiter cannot create session for Drive 1
    unassigned_create = await client.post(
        "/api/v1/interviews/sessions",
        json={
            "drive_id": env["drive1"].id,
            "session_title": "Unauthorized Session",
            "session_type": "TECHNICAL_INTERVIEW",
            "session_date": "2026-12-20",
            "session_window": "MORNING",
        },
        headers=recruiter_unassigned_headers,
    )
    assert unassigned_create.status_code == 403
    assert "not assigned" in unassigned_create.json()["error"]["message"]