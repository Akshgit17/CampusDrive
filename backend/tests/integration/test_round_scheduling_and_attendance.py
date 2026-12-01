from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.modules.applications.models import Application
from app.modules.auth.models import User
from app.modules.companies.models import Company, InstitutionCompanyRelationship
from app.modules.drives.models import DriveEligibleBatch, JobPosition, PlacementDrive
from app.modules.institutions.models import AcademicBatch, DegreeProgram, Department, Institution
from app.modules.rounds.models import CandidateRoundResult, RecruitmentRound
from app.modules.students.models import StudentDocument, StudentProfile


@pytest.fixture
async def setup_phase_b_env(db_session: AsyncSession):
    uid = datetime.now().strftime("%f")
    inst = Institution(name=f"Phase B Tech Inst {uid}", code=f"PB_{uid}", subdomain=f"pb{uid}", status="ACTIVE")
    db_session.add(inst)
    await db_session.flush()

    dept = Department(institution_id=inst.id, name="Computer Science", code=f"CS_{uid}")
    db_session.add(dept)
    await db_session.flush()

    deg = DegreeProgram(institution_id=inst.id, department_id=dept.id, name="B.Tech CS")
    db_session.add(deg)
    await db_session.flush()

    batch = AcademicBatch(institution_id=inst.id, degree_program_id=deg.id, graduation_year=2026, batch_name="2022-2026")
    db_session.add(batch)
    await db_session.flush()

    tpo = User(email=f"tpo_{uid}@pb.edu", full_name="TPO Officer", role="PLACEMENT_OFFICER", institution_id=inst.id, password_hash="pw")
    stud_user = User(email=f"stud_{uid}@pb.edu", full_name="PhaseB Candidate", role="STUDENT", institution_id=inst.id, password_hash="pw")
    db_session.add_all([tpo, stud_user])
    await db_session.flush()

    profile = StudentProfile(
        user_id=stud_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch.id,
        roll_number=f"PB26_{uid}",
        cgpa=8.8,
        active_backlogs=0,
    )
    db_session.add(profile)
    await db_session.flush()

    doc = StudentDocument(student_id=profile.id, institution_id=inst.id, document_type="RESUME", title="Test_Resume.pdf", file_path="resumes/test.pdf", file_size_bytes=2048, mime_type="application/pdf")
    db_session.add(doc)
    await db_session.flush()

    company = Company(legal_name=f"Google Alpha {uid}", business_type="PVT_LTD", website="https://google.com", industry="Tech")
    db_session.add(company)
    await db_session.flush()

    rel = InstitutionCompanyRelationship(institution_id=inst.id, company_id=company.id, partnership_status="APPROVED", approved_by_user_id=tpo.id)
    db_session.add(rel)
    await db_session.flush()

    now = datetime.now(timezone.utc)
    drive = PlacementDrive(
        institution_id=inst.id,
        company_id=company.id,
        title=f"Cloud & Enterprise Drive {uid}",
        drive_code=f"DRV_{uid}",
        status="PUBLISHED",
        application_deadline=now + timedelta(days=5),
        created_by_user_id=tpo.id,
    )
    db_session.add(drive)
    await db_session.flush()

    pos1 = JobPosition(drive_id=drive.id, role_title="Cloud Backend Engineer", description="Go/Python backend", total_ctc=1800000.0, openings=5)
    pos2 = JobPosition(drive_id=drive.id, role_title="Full Stack Engineer", description="React/FastAPI", total_ctc=1500000.0, openings=3)
    db_session.add_all([pos1, pos2])
    await db_session.flush()

    # Create application for student
    app = Application(
        drive_id=drive.id,
        student_id=profile.id,
        job_position_id=pos1.id,
        resume_document_id=doc.id,
        status="APPLIED",
        source="MANUAL",
        applied_at=now,
    )
    db_session.add(app)
    await db_session.flush()
    await db_session.commit()

    return {
        "inst": inst,
        "tpo": tpo,
        "stud_user": stud_user,
        "profile": profile,
        "drive": drive,
        "pos1": pos1,
        "pos2": pos2,
        "application": app,
    }


@pytest.mark.asyncio
async def test_round_scheduling_and_updating(client: AsyncClient, setup_phase_b_env):
    env = setup_phase_b_env
    tpo = env["tpo"]
    drive = env["drive"]

    tpo_token = create_access_token(subject=str(tpo.id), role=str(tpo.role), institution_id=tpo.institution_id)
    headers = {"Authorization": f"Bearer {tpo_token}"}

    # 1. Create Round 1 with scheduling and logistics
    round_payload = {
        "round_number": 1,
        "name": "Online Coding Assessment",
        "round_type": "ONLINE_TEST",
        "description": "DSA & System Design Multiple Choice & Coding",
        "cutoff_score": 70.0,
        "scheduled_date": "2026-12-01",
        "start_time": "10:00 AM",
        "end_time": "12:00 PM",
        "venue_mode": "VIRTUAL",
        "venue_location": "HackerRank Testing Platform",
        "meeting_link": "https://hackerrank.com/tests/campusdrive-2026",
        "instructions": "Ensure webcam is on and no external tabs are opened.",
        "status": "SCHEDULED",
    }
    resp = await client.post(f"/api/v1/drives/{drive.id}/rounds", json=round_payload, headers=headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()["data"]
    round_id = data["id"]
    assert data["name"] == "Online Coding Assessment"
    assert data["scheduled_date"] == "2026-12-01"
    assert data["venue_mode"] == "VIRTUAL"
    assert data["total_candidates"] == 1  # auto-seeded with student applicant

    # 2. Update Round 1 via PUT
    update_payload = {
        "name": "Technical & Coding Assessment",
        "start_time": "11:00 AM",
        "end_time": "01:00 PM",
        "venue_location": "Auditorium Hall B",
        "venue_mode": "HYBRID",
        "instructions": "Bring college ID card and laptop charger.",
    }
    resp_put = await client.put(f"/api/v1/drives/{drive.id}/rounds/{round_id}", json=update_payload, headers=headers)
    assert resp_put.status_code == 200, resp_put.text
    updated = resp_put.json()["data"]
    assert updated["name"] == "Technical & Coding Assessment"
    assert updated["start_time"] == "11:00 AM"
    assert updated["venue_mode"] == "HYBRID"
    assert updated["venue_location"] == "Auditorium Hall B"


@pytest.mark.asyncio
async def test_student_timeline_and_attendance_cockpit(client: AsyncClient, setup_phase_b_env):
    env = setup_phase_b_env
    tpo = env["tpo"]
    stud_user = env["stud_user"]
    drive = env["drive"]
    app = env["application"]

    tpo_token = create_access_token(subject=str(tpo.id), role=str(tpo.role), institution_id=tpo.institution_id)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    stud_token = create_access_token(subject=str(stud_user.id), role=str(stud_user.role), institution_id=stud_user.institution_id)
    stud_headers = {"Authorization": f"Bearer {stud_token}"}

    # 1. TPO creates Round 1
    round_payload = {
        "round_number": 1,
        "name": "Technical Interview 1",
        "round_type": "TECHNICAL_INTERVIEW",
        "scheduled_date": "2026-12-05",
        "start_time": "09:00 AM",
        "end_time": "05:00 PM",
        "venue_mode": "OFFLINE",
        "venue_location": "Seminar Hall 3",
        "instructions": "Prepare standard algorithms and final year project slides.",
    }
    res_r = await client.post(f"/api/v1/drives/{drive.id}/rounds", json=round_payload, headers=tpo_headers)
    assert res_r.status_code == 201
    round_id = res_r.json()["data"]["id"]

    # 2. Student views their timeline: GET /drives/{drive_id}/my-rounds
    res_timeline = await client.get(f"/api/v1/drives/{drive.id}/my-rounds", headers=stud_headers)
    assert res_timeline.status_code == 200, res_timeline.text
    timeline = res_timeline.json()["data"]
    assert timeline["drive_id"] == drive.id
    assert len(timeline["rounds"]) == 1
    r_item = timeline["rounds"][0]
    assert r_item["name"] == "Technical Interview 1"
    assert r_item["venue_location"] == "Seminar Hall 3"
    assert r_item["candidate_status"] == "PENDING"
    assert r_item["attendance_status"] == "UNMARKED"

    # 3. TPO views Attendance Cockpit roster: GET /drives/{drive_id}/rounds/{round_id}/attendance
    res_roster = await client.get(f"/api/v1/drives/{drive.id}/rounds/{round_id}/attendance", headers=tpo_headers)
    assert res_roster.status_code == 200, res_roster.text
    roster = res_roster.json()["data"]
    assert roster["total_candidates"] == 1
    assert roster["unmarked_count"] == 1
    assert roster["present_count"] == 0
    assert roster["turnout_percentage"] == 0.0

    # 4. TPO marks candidate attendance as PRESENT: PUT /drives/{drive_id}/rounds/{round_id}/attendance/{application_id}
    att_payload = {
        "attendance_status": "PRESENT",
        "attendance_notes": "Checked in at Hall Gate by TPO",
    }
    res_mark = await client.put(f"/api/v1/drives/{drive.id}/rounds/{round_id}/attendance/{app.id}", json=att_payload, headers=tpo_headers)
    assert res_mark.status_code == 200, res_mark.text
    mark_data = res_mark.json()["data"]
    assert mark_data["attendance_status"] == "PRESENT"
    assert mark_data["checked_in_at"] is not None
    assert mark_data["attendance_notes"] == "Checked in at Hall Gate by TPO"

    # 5. Verify turnout KPI is updated
    res_roster2 = await client.get(f"/api/v1/drives/{drive.id}/rounds/{round_id}/attendance", headers=tpo_headers)
    roster2 = res_roster2.json()["data"]
    assert roster2["present_count"] == 1
    assert roster2["unmarked_count"] == 0
    assert roster2["turnout_percentage"] == 100.0


@pytest.mark.asyncio
async def test_enhanced_drive_pipeline_with_roles_and_availability(client: AsyncClient, setup_phase_b_env):
    env = setup_phase_b_env
    tpo = env["tpo"]
    drive = env["drive"]
    pos1 = env["pos1"]
    pos2 = env["pos2"]

    tpo_token = create_access_token(subject=str(tpo.id), role=str(tpo.role), institution_id=tpo.institution_id)
    headers = {"Authorization": f"Bearer {tpo_token}"}

    # Pipeline fetch: GET /api/v1/drives/{drive_id}/pipeline
    res = await client.get(f"/api/v1/drives/{drive.id}/pipeline", headers=headers)
    assert res.status_code == 200, res.text
    pipeline = res.json()["data"]

    assert pipeline["drive_id"] == drive.id
    assert pipeline["total_registered"] == 1
    assert len(pipeline["roles_breakdown"]) == 2
    rb1 = next(r for r in pipeline["roles_breakdown"] if r["position_id"] == pos1.id)
    assert rb1["role_title"] == "Cloud Backend Engineer"
    assert rb1["registered_count"] == 1
    assert rb1["openings"] == 5

    assert len(pipeline["candidates"]) == 1
    cand = pipeline["candidates"][0]
    assert cand["job_position_title"] == "Cloud Backend Engineer"
    assert cand["availability_status"] == "AVAILABLE"

    # Test filtering by position_id
    res_filt1 = await client.get(f"/api/v1/drives/{drive.id}/pipeline?position_id={pos1.id}", headers=headers)
    assert len(res_filt1.json()["data"]["candidates"]) == 1

    res_filt2 = await client.get(f"/api/v1/drives/{drive.id}/pipeline?position_id={pos2.id}", headers=headers)
    assert len(res_filt2.json()["data"]["candidates"]) == 0
