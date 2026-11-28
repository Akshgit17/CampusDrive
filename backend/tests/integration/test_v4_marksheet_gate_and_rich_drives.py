import io
from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import create_access_token, hash_password
from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.drives.models import PlacementDrive
from app.modules.institutions.models import AcademicBatch, DegreeProgram, Department, Institution
from app.modules.students.models import StudentProfile


async def get_auth_headers(client: AsyncClient, email: str, subdomain: str) -> dict:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
        headers={"Host": f"{subdomain}.campusdrive.local"},
    )
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["data"]["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "Host": f"{subdomain}.campusdrive.local",
    }


@pytest.fixture
async def v4_test_env(db_session: AsyncSession):
    # 1. Institution
    inst = Institution(
        name="V4 Engineering College",
        code="V4ENG",
        subdomain="v4eng",
        status="ACTIVE",
    )
    db_session.add(inst)
    await db_session.flush()

    # 2. Dept & Batch
    dept = Department(
        institution_id=inst.id,
        name="Computer Science & Engineering",
        course_name="B.Tech. - Computer Science & Engineering",
        code="CSE",
        is_active=True,
    )
    db_session.add(dept)
    await db_session.flush()

    prog = DegreeProgram(
        institution_id=inst.id,
        department_id=dept.id,
        name="B.Tech. - Computer Science & Engineering",
        graduation_level="UNDERGRADUATE",
        duration_years=4,
    )
    db_session.add(prog)
    await db_session.flush()

    batch_2026 = AcademicBatch(
        institution_id=inst.id,
        degree_program_id=prog.id,
        graduation_year=2026,
        batch_name="Batch of 2026",
        is_placement_active=True,
    )
    db_session.add(batch_2026)
    await db_session.flush()

    # 3. Users: TPO and Student
    tpo_user = User(
        institution_id=inst.id,
        email="tpo.v4@v4eng.ac.in",
        password_hash=hash_password("Password123!"),
        full_name="Prof. Sharma TPO",
        role=UserRole.PLACEMENT_OFFICER,
        is_active=True,
    )
    student_user = User(
        institution_id=inst.id,
        email="student.v4@v4eng.ac.in",
        password_hash=hash_password("Password123!"),
        full_name="Rohit Verma",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([tpo_user, student_user])
    await db_session.flush()

    # 4. Student Profile in DRAFT (unverified)
    student_prof = StudentProfile(
        user_id=student_user.id,
        institution_id=inst.id,
        department_id=dept.id,
        batch_id=batch_2026.id,
        roll_number="V4ENG2601",
        gender="MALE",
        date_of_birth=date(2004, 3, 15),
        is_verified=False,
        verification_status="DRAFT",
    )
    db_session.add(student_prof)

    # 5. Company
    company = Company(
        legal_name="Bidyut Innovation Pvt Ltd",
        trade_name="Bidyut Innovation",
        business_type="PRIVATE_LIMITED",
        website="https://bidyut.io",
        industry="Information Technology",
        description="Clean tech and smart energy innovation",
        institution_id=inst.id,
        hr_contact_name="Aarav Singh",
        hr_contact_email="hr@bidyut.io",
        hr_contact_phone="+91 9876543210",
        is_active=True,
    )
    db_session.add(company)
    await db_session.commit()

    return {
        "inst": inst,
        "dept": dept,
        "batch": batch_2026,
        "tpo_user": tpo_user,
        "student_user": student_user,
        "student_prof": student_prof,
        "company": company,
    }


@pytest.mark.asyncio
async def test_v4_marksheet_gate_and_multi_role_drives(client: AsyncClient, v4_test_env: dict):
    env = v4_test_env
    subdomain = env["inst"].subdomain

    student_headers = await get_auth_headers(client, env["student_user"].email, subdomain)
    tpo_headers = await get_auth_headers(client, env["tpo_user"].email, subdomain)

    # 1. Student attempts to submit profile for verification with no marksheets -> 400 Bad Request
    res_submit_early = await client.post(
        "/api/v1/students/me/submit-for-verification",
        headers=student_headers,
    )
    assert res_submit_early.status_code == 400
    assert "Missing required documents" in res_submit_early.json()["error"]["message"]

    # 2. Student uploads 10th, 12th, and College marksheets + Resume
    dummy_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    
    # 10th marksheet
    res_10th = await client.post(
        "/api/v1/students/me/documents",
        data={"document_type": "TENTH_MARKSHEET", "title": "Class 10 Marksheet"},
        files={"file": ("10th_marksheet.pdf", dummy_pdf, "application/pdf")},
        headers=student_headers,
    )
    assert res_10th.status_code == 201

    # 12th marksheet
    res_12th = await client.post(
        "/api/v1/students/me/documents",
        data={"document_type": "TWELFTH_MARKSHEET", "title": "Class 12 Marksheet"},
        files={"file": ("12th_marksheet.pdf", dummy_pdf, "application/pdf")},
        headers=student_headers,
    )
    assert res_12th.status_code == 201

    # College marksheet
    res_coll = await client.post(
        "/api/v1/students/me/documents",
        data={"document_type": "COLLEGE_MARKSHEET", "title": "Semester 6 Grade Sheet"},
        files={"file": ("college_marksheet.pdf", dummy_pdf, "application/pdf")},
        headers=student_headers,
    )
    assert res_coll.status_code == 201

    # PDF Resume
    res_res = await client.post(
        "/api/v1/students/me/documents",
        data={"document_type": "RESUME", "title": "Primary Resume", "is_default": "true"},
        files={"file": ("rohit_verma_resume.pdf", dummy_pdf, "application/pdf")},
        headers=student_headers,
    )
    assert res_res.status_code == 201
    resume_id = res_res.json()["data"]["id"]

    # 3. Student updates academic marks
    res_acad = await client.put(
        "/api/v1/students/me/academics",
        json={
            "tenth_percentage": 88.5,
            "tenth_board": "CBSE",
            "tenth_passing_year": 2020,
            "twelfth_percentage": 84.0,
            "twelfth_board": "CBSE",
            "twelfth_passing_year": 2022,
            "cgpa": 8.65,
            "college_percentage": 82.0,
            "active_backlogs": 0,
            "dead_backlogs": 0,
        },
        headers=student_headers,
    )
    assert res_acad.status_code == 200
    assert res_acad.json()["data"]["cgpa"] == 8.65

    # 4. Now student submits profile for verification -> 200 OK (Status: SUBMITTED)
    res_submit = await client.post(
        "/api/v1/students/me/submit-for-verification",
        headers=student_headers,
    )
    assert res_submit.status_code == 200, res_submit.json()
    assert res_submit.json()["data"]["verification_status"] == "SUBMITTED"

    # 5. TPO creates a rich multi-role Campus Drive (Matching v4 Specification)
    now = datetime.now(timezone.utc)
    res_drive = await client.post(
        "/api/v1/drives",
        json={
            "company_id": env["company"].id,
            "title": "Bidyut Innovation Campus Drive 2026",
            "subtitle": "CAMPUS DRIVE",
            "drive_code": "BIDYUT-2026-CAMPUS",
            "drive_mode": "ON_CAMPUS",
            "employment_type": "FULL_TIME",
            "job_locations": ["Indore", "PAN India"],
            "application_deadline": (now + timedelta(days=10)).isoformat(),
            "withdrawal_deadline": (now + timedelta(days=8)).isoformat(),
            "drive_date": (now + timedelta(days=15)).strftime("%Y-%m-%d"),
            "company_overview": "Leading smart energy solutions provider",
            "selection_process": "Online test followed by technical and HR interview rounds",
            "bond_required": True,
            "bond_status_text": "YES",
            "bond_duration_months": 18,
            "bond_duration_text": "1.5 Years (Excluding Internship)",
            "bond_amount_text": "Equivalent to 3 months salary / 90 Days Notice Period",
            "bond_details": "Standard service agreement for 18 months",
            "eligible_batch_ids": [env["batch"].id],
            "positions": [
                {
                    "role_title": "STAM Technical Trainer & Curriculum Developer",
                    "description": "Deliver advanced technical curriculum and training programs.",
                    "job_type": "FULL_TIME",
                    "employment_type_label": "Full Time",
                    "location": "Indore",
                    "total_ctc": 2.88,
                    "ctc_min": 2.433,
                    "ctc_max": 2.88,
                    "ctc_display": "INR 2,43,300 - INR 2,88,000",
                    "joining_date_text": "4th January, 2027",
                    "required_skills": ["Python", "AWS", "Docker", "Curriculum Design"],
                    "salary_annexure": {
                        "fixed_salary_monthly": "20,275/-",
                        "fixed_salary_annual": "2,43,300/-",
                        "variable_salary_monthly": "NA",
                        "variable_salary_annual": "NA",
                        "deductions_monthly": "PF Rs. 3,600/- PT Rs. 125/-",
                        "deductions_annual": "PF Rs. 43,200/- PT Rs. 1,500/-",
                        "perks_benefits": "PF & Medical Insurance",
                        "ctc_offered_monthly": "24,000/-",
                        "ctc_offered_annual": "2,88,000/-",
                    },
                },
                {
                    "role_title": "Technical Support Engineer",
                    "description": "Provide cloud application support and client triage.",
                    "job_type": "FULL_TIME",
                    "employment_type_label": "Full Time",
                    "location": "Hybrid",
                    "total_ctc": 3.20,
                    "ctc_display": "INR 3,20,000",
                    "required_skills": ["Linux", "SQL", "Networking"],
                },
            ],
        },
        headers=tpo_headers,
    )
    assert res_drive.status_code == 201, res_drive.json()
    drive_id = res_drive.json()["data"]["id"]
    pos_id = res_drive.json()["data"]["positions"][0]["id"]
    assert res_drive.json()["data"]["subtitle"] == "CAMPUS DRIVE"
    assert res_drive.json()["data"]["bond_status_text"] == "YES"

    # Publish drive
    res_pub = await client.post(
        f"/api/v1/drives/{drive_id}/publish",
        json={"action": "PUBLISH"},
        headers=tpo_headers,
    )
    assert res_pub.status_code == 200

    # 6. Unverified Student attempts to apply -> strictly BLOCKED with 403 Forbidden
    res_blocked = await client.post(
        f"/api/v1/drives/{drive_id}/apply",
        json={
            "drive_id": drive_id,
            "job_position_id": pos_id,
            "resume_document_id": resume_id,
            "bond_acknowledged": True,
            "details_acknowledged": True,
        },
        headers=student_headers,
    )
    assert res_blocked.status_code == 403
    assert "must be verified and approved by the TPO or Student Coordinator" in res_blocked.json()["error"]["message"]

    # 7. TPO reviews verification queue and approves student
    res_queue = await client.get("/api/v1/students/verification/queue", headers=tpo_headers)
    assert res_queue.status_code == 200
    queue_students = res_queue.json()["data"]
    assert any(s["roll_number"] == "V4ENG2601" for s in queue_students)

    # TPO approves student
    res_verify = await client.post(
        f"/api/v1/students/{env['student_prof'].id}/review-verification",
        json={"decision": "VERIFIED", "notes": "10th, 12th, and semester grade sheets verified against records."},
        headers=tpo_headers,
    )
    assert res_verify.status_code == 200
    assert res_verify.json()["data"]["verification_status"] == "VERIFIED"
    assert res_verify.json()["data"]["is_verified"] is True

    # 8. Student profile is now locked from direct editing
    res_locked_edit = await client.put(
        "/api/v1/students/me/academics",
        json={"cgpa": 9.99},
        headers=student_headers,
    )
    assert res_locked_edit.status_code in [400, 403]
    assert "locked" in res_locked_edit.json()["error"]["message"].lower()

    # 9. Now Verified Student successfully applies with selected Job Role & Bond acknowledgment
    res_apply_success = await client.post(
        f"/api/v1/drives/{drive_id}/apply",
        json={
            "drive_id": drive_id,
            "job_position_id": pos_id,
            "resume_document_id": resume_id,
            "bond_acknowledged": True,
            "details_acknowledged": True,
        },
        headers=student_headers,
    )
    assert res_apply_success.status_code == 201
    app_data = res_apply_success.json()["data"]
    assert app_data["status"] == "APPLIED"
    assert app_data["job_position_id"] == pos_id
    assert app_data["bond_acknowledged_at"] is not None

    # 10. Student checks their application list
    res_my_apps = await client.get("/api/v1/applications/my-applications", headers=student_headers)
    assert res_my_apps.status_code == 200
    assert len(res_my_apps.json()["data"]) == 1
    assert res_my_apps.json()["data"][0]["drive_title"] == "Bidyut Innovation Campus Drive 2026"
