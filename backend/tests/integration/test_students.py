import io
import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import hash_password
from app.modules.auth.models import User, UserSession
from app.modules.institutions.models import (
    AcademicBatch,
    DegreeProgram,
    Department,
    FacultyDepartmentMapping,
    Institution,
    InstitutionSettings,
)
from app.modules.students.models import (
    AcademicRecord,
    ProfileChangeRequest,
    StudentDocument,
    StudentProfile,
)


@pytest.fixture
async def setup_student_test_environment(db_session: AsyncSession):
    # Setup test institution, departments, batches, and users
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
        batch_name="B.Tech CSE 2022-2026",
    )
    batch_ece = AcademicBatch(
        institution_id=institution.id,
        degree_program_id=prog_ece.id,
        graduation_year=2026,
        batch_name="B.Tech ECE 2022-2026",
    )
    db_session.add_all([batch_cse, batch_ece])
    await db_session.flush()

    pwd_hash = hash_password("SecurePass123!")

    # Student 1 (CSE)
    student1_user = User(
        email="ananya.sharma@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Ananya Sharma",
        phone_number="+919876543210",
        institution_id=institution.id,
        role=UserRole.STUDENT.value,
        is_active=True,
        is_verified=True,
    )
    # Student 2 (ECE)
    student2_user = User(
        email="rohan.mehta@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Rohan Mehta",
        phone_number="+919876543211",
        institution_id=institution.id,
        role=UserRole.STUDENT.value,
        is_active=True,
        is_verified=True,
    )
    # Faculty Coordinator mapped strictly to CSE
    coordinator_cse = User(
        email="coordinator.cse@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Prof. Rahul Kulkarni",
        institution_id=institution.id,
        role=UserRole.FACULTY_COORDINATOR.value,
        is_active=True,
        is_verified=True,
    )
    # Placement Officer
    tpo_user = User(
        email="tpo@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Dr. Sanjay Patil",
        institution_id=institution.id,
        role=UserRole.PLACEMENT_OFFICER.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add_all([student1_user, student2_user, coordinator_cse, tpo_user])
    await db_session.flush()

    # Map coordinator strictly to CSE
    coord_mapping = FacultyDepartmentMapping(
        user_id=coordinator_cse.id,
        department_id=dept_cse.id,
        institution_id=institution.id,
        can_verify_academics=True,
    )
    db_session.add(coord_mapping)
    await db_session.commit()

    yield {
        "institution": institution,
        "dept_cse": dept_cse,
        "dept_ece": dept_ece,
        "batch_cse": batch_cse,
        "batch_ece": batch_ece,
        "student1_user": student1_user,
        "student2_user": student2_user,
        "coordinator_cse": coordinator_cse,
        "tpo_user": tpo_user,
    }

    # Teardown
    await db_session.execute(delete(ProfileChangeRequest))
    await db_session.execute(delete(StudentDocument))
    await db_session.execute(delete(AcademicRecord))
    await db_session.execute(delete(StudentProfile))
    await db_session.execute(delete(FacultyDepartmentMapping))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(InstitutionSettings))
    await db_session.execute(delete(UserSession))
    await db_session.execute(delete(User))
    await db_session.execute(delete(Institution))
    await db_session.commit()


async def get_auth_token(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass123!"},
    )
    assert res.status_code == 200
    return res.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_student_profile_creation_and_profile_strength(
    client: AsyncClient, setup_student_test_environment: dict, db_session: AsyncSession
):
    env = setup_student_test_environment
    token = await get_auth_token(client, env["student1_user"].email)
    headers = {"Authorization": f"Bearer {token}"}

    # Manually provision student profile via service/db
    profile = StudentProfile(
        user_id=env["student1_user"].id,
        institution_id=env["institution"].id,
        department_id=env["dept_cse"].id,
        batch_id=env["batch_cse"].id,
        roll_number="21CSE0142",
        skills=["Python", "FastAPI", "React"],
        linkedin_url="https://linkedin.com/in/ananyasharma",
        github_url="https://github.com/ananyasharma",
    )
    db_session.add(profile)
    await db_session.flush()

    academics = AcademicRecord(
        student_id=profile.id,
        institution_id=env["institution"].id,
        current_cgpa=8.72,
        tenth_percentage=94.50,
        twelfth_percentage=91.20,
        active_backlogs=0,
        historical_backlogs=0,
        is_locked_for_editing=False,
    )
    db_session.add(academics)
    await db_session.commit()

    # Fetch /me/profile
    res = await client.get("/api/v1/students/me/profile", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["roll_number"] == "21CSE0142"
    assert data["academic_record"]["current_cgpa"] == 8.72
    assert data["profile_strength_percent"] >= 50


@pytest.mark.asyncio
async def test_academic_record_locking_and_change_request(
    client: AsyncClient, setup_student_test_environment: dict, db_session: AsyncSession
):
    env = setup_student_test_environment
    s1_token = await get_auth_token(client, env["student1_user"].email)
    s1_headers = {"Authorization": f"Bearer {s1_token}"}

    coord_token = await get_auth_token(client, env["coordinator_cse"].email)
    coord_headers = {"Authorization": f"Bearer {coord_token}"}

    # Provision profile
    profile = StudentProfile(
        user_id=env["student1_user"].id,
        institution_id=env["institution"].id,
        department_id=env["dept_cse"].id,
        batch_id=env["batch_cse"].id,
        roll_number="21CSE0142",
    )
    db_session.add(profile)
    await db_session.flush()

    academics = AcademicRecord(
        student_id=profile.id,
        institution_id=env["institution"].id,
        current_cgpa=8.20,
        tenth_percentage=90.0,
        active_backlogs=1,
        is_locked_for_editing=False,
    )
    db_session.add(academics)
    await db_session.commit()

    # 1. While unlocked, student updates active backlogs to 0
    res_unlock_edit = await client.put(
        "/api/v1/students/me/academics",
        json={"active_backlogs": 0},
        headers=s1_headers,
    )
    assert res_unlock_edit.status_code == 200
    assert res_unlock_edit.json()["data"]["active_backlogs"] == 0

    # 2. Faculty coordinator verifies and locks marks
    res_verify = await client.post(
        "/api/v1/students/verify-academics",
        json={"student_id": profile.id, "action": "APPROVE_AND_LOCK"},
        headers=coord_headers,
    )
    assert res_verify.status_code == 200
    assert res_verify.json()["data"]["is_verified"] is True
    assert res_verify.json()["data"]["academic_record"]["is_locked_for_editing"] is True

    # 3. Student attempts direct edit on locked marks -> Must FAIL (400 MARKS_LOCKED)
    res_locked_edit = await client.put(
        "/api/v1/students/me/academics",
        json={"current_cgpa": 8.75},
        headers=s1_headers,
    )
    assert res_locked_edit.status_code == 400
    assert res_locked_edit.json()["error"]["code"] == "MARKS_LOCKED"

    # 4. Student submits formal change request
    res_cr = await client.post(
        "/api/v1/students/me/change-requests",
        json={
            "field_name": "current_cgpa",
            "new_value": "8.75",
            "reason": "Semester 6 re-evaluation increased overall CGPA from 8.20 to 8.75",
        },
        headers=s1_headers,
    )
    assert res_cr.status_code == 201
    cr_id = res_cr.json()["data"]["id"]
    assert res_cr.json()["data"]["status"] == "PENDING"

    # 5. Faculty coordinator approves change request
    res_review = await client.post(
        f"/api/v1/students/change-requests/{cr_id}/review",
        json={"action": "APPROVE", "review_notes": "Re-evaluation marksheet verified"},
        headers=coord_headers,
    )
    assert res_review.status_code == 200
    assert res_review.json()["data"]["status"] == "APPROVED"

    # 6. Verify academic record now reflects 8.75
    profile_check = await client.get("/api/v1/students/me/profile", headers=s1_headers)
    assert profile_check.json()["data"]["academic_record"]["current_cgpa"] == 8.75


@pytest.mark.asyncio
async def test_faculty_coordinator_department_verification_scoping(
    client: AsyncClient, setup_student_test_environment: dict, db_session: AsyncSession
):
    env = setup_student_test_environment
    coord_token = await get_auth_token(client, env["coordinator_cse"].email)
    coord_headers = {"Authorization": f"Bearer {coord_token}"}

    # Create ECE student
    ece_profile = StudentProfile(
        user_id=env["student2_user"].id,
        institution_id=env["institution"].id,
        department_id=env["dept_ece"].id,
        batch_id=env["batch_ece"].id,
        roll_number="21ECE0088",
    )
    db_session.add(ece_profile)
    await db_session.flush()

    ece_academics = AcademicRecord(
        student_id=ece_profile.id,
        institution_id=env["institution"].id,
        current_cgpa=7.50,
        tenth_percentage=85.0,
    )
    db_session.add(ece_academics)
    await db_session.commit()

    # CSE coordinator attempting to verify ECE student must FAIL (403 DEPT_VERIFICATION_RESTRICTED)
    res_forbidden = await client.post(
        "/api/v1/students/verify-academics",
        json={"student_id": ece_profile.id, "action": "APPROVE_AND_LOCK"},
        headers=coord_headers,
    )
    assert res_forbidden.status_code == 403
    assert res_forbidden.json()["error"]["code"] == "DEPT_VERIFICATION_RESTRICTED"

    # Placement Officer can verify any department
    tpo_token = await get_auth_token(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    res_tpo_ok = await client.post(
        "/api/v1/students/verify-academics",
        json={"student_id": ece_profile.id, "action": "APPROVE_AND_LOCK"},
        headers=tpo_headers,
    )
    assert res_tpo_ok.status_code == 200
    assert res_tpo_ok.json()["data"]["is_verified"] is True


@pytest.mark.asyncio
async def test_resume_upload_and_default_switch(
    client: AsyncClient, setup_student_test_environment: dict, db_session: AsyncSession
):
    env = setup_student_test_environment
    s1_token = await get_auth_token(client, env["student1_user"].email)
    s1_headers = {"Authorization": f"Bearer {s1_token}"}

    profile = StudentProfile(
        user_id=env["student1_user"].id,
        institution_id=env["institution"].id,
        department_id=env["dept_cse"].id,
        batch_id=env["batch_cse"].id,
        roll_number="21CSE0142",
    )
    db_session.add(profile)
    await db_session.commit()

    # Upload Resume 1
    file_content_1 = b"%PDF-1.4 Mock resume content for testing CampusDrive upload 1"
    files_1 = {"file": ("ananya_resume_v1.pdf", io.BytesIO(file_content_1), "application/pdf")}
    data_1 = {"title": "General SDE Resume", "is_default": "true"}

    res_upload_1 = await client.post(
        "/api/v1/students/me/resumes",
        data=data_1,
        files=files_1,
        headers=s1_headers,
    )
    assert res_upload_1.status_code == 201
    doc1_id = res_upload_1.json()["data"]["id"]
    assert res_upload_1.json()["data"]["is_default_resume"] is True

    # Upload Resume 2 (not default)
    file_content_2 = b"%PDF-1.4 Mock resume content for testing CampusDrive upload 2"
    files_2 = {"file": ("ananya_ai_resume.pdf", io.BytesIO(file_content_2), "application/pdf")}
    data_2 = {"title": "AI/ML Focused Resume", "is_default": "false"}

    res_upload_2 = await client.post(
        "/api/v1/students/me/resumes",
        data=data_2,
        files=files_2,
        headers=s1_headers,
    )
    assert res_upload_2.status_code == 201
    doc2_id = res_upload_2.json()["data"]["id"]
    assert res_upload_2.json()["data"]["is_default_resume"] is False

    # Switch Resume 2 to default
    res_switch = await client.put(
        f"/api/v1/students/me/resumes/{doc2_id}/default",
        headers=s1_headers,
    )
    assert res_switch.status_code == 200
    assert res_switch.json()["data"]["is_default_resume"] is True


@pytest.mark.asyncio
async def test_universal_csv_import_wizard_dry_run_and_commit(
    client: AsyncClient, setup_student_test_environment: dict
):
    env = setup_student_test_environment
    tpo_token = await get_auth_token(client, env["tpo_user"].email)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    csv_data = """URN,Candidate Name,Mail ID,Contact,Dept,Year of Passing,Overall CGPA,10th %,12th %,Live KT,Dead Backlogs
21CSE0501,Aditi Verma,aditi.verma@sit.edu.in,9876500001,CSE,2026,9.15,95.0,92.5,0,0
21CSE0502,Vikram Rao,vikram.rao@sit.edu.in,9876500002,CSE,2026,8.40,88.0,85.0,1,1
21ECE0503,Sneha Nair,sneha.nair@sit.edu.in,9876500003,ECE,2026,7.90,82.5,80.0,0,0
"""
    # 1. Dry run
    files = {"file": ("students_import.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    res_dry = await client.post(
        "/api/v1/students/bulk-import?dry_run=true",
        files=files,
        headers=tpo_headers,
    )
    assert res_dry.status_code == 200
    dry_body = res_dry.json()["data"]
    assert dry_body["is_dry_run"] is True
    assert dry_body["total_rows"] == 3
    assert dry_body["valid_rows_count"] == 3
    assert dry_body["error_rows_count"] == 0
    assert len(dry_body["sample_preview"]) == 3

    # 2. Commit mode
    files_commit = {"file": ("students_import.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    res_commit = await client.post(
        "/api/v1/students/bulk-import?dry_run=false",
        files=files_commit,
        headers=tpo_headers,
    )
    assert res_commit.status_code == 200
    commit_body = res_commit.json()["data"]
    assert commit_body["is_dry_run"] is False
    assert commit_body["imported_count"] == 3

    # 3. Verify students now exist and are queryable in student directory
    res_list = await client.get("/api/v1/students?search=Aditi", headers=tpo_headers)
    assert res_list.status_code == 200
    students = res_list.json()["data"]
    assert len(students) == 1
    assert students[0]["roll_number"] == "21CSE0501"
    assert students[0]["academic_record"]["current_cgpa"] == 9.15