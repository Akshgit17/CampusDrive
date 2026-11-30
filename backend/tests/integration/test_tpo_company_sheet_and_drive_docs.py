import io
import openpyxl
import uuid
from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.core.security import create_access_token, hash_password
from app.modules.applications.models import Application
from app.modules.auth.models import User
from app.modules.companies.models import Company, InstitutionCompanyRelationship
from app.modules.drives.models import DriveDocument, JobPosition, PlacementDrive
from app.modules.institutions.models import AcademicBatch, DegreeProgram, Department, Institution
from app.modules.students.models import AcademicRecord, StudentDocument, StudentProfile


@pytest.fixture
async def setup_env(db_session: AsyncSession):
    uid = uuid.uuid4().hex[:6]
    inst = Institution(name=f"Medicaps Inst {uid}", code=f"MED_{uid}", subdomain=f"med_{uid}", status="ACTIVE")
    db_session.add(inst)
    await db_session.flush()

    dept = Department(institution_id=inst.id, name=f"CS_{uid}", code=f"CS_{uid}", is_active=True)
    db_session.add(dept)
    await db_session.flush()

    prog = DegreeProgram(department_id=dept.id, institution_id=inst.id, name=f"B.Tech {uid}")
    db_session.add(prog)
    await db_session.flush()

    batch = AcademicBatch(institution_id=inst.id, degree_program_id=prog.id, graduation_year=2026, batch_name="2026", is_placement_active=True)
    db_session.add(batch)
    await db_session.flush()

    tpo = User(email=f"tpo_{uid}@medicaps.ac.in", password_hash=hash_password("Pass@123"), role=UserRole.PLACEMENT_OFFICER, institution_id=inst.id, full_name="TPO Officer")
    stud_user = User(email=f"stud_{uid}@medicaps.ac.in", password_hash=hash_password("Pass@123"), role=UserRole.STUDENT, institution_id=inst.id, full_name="Test Student")
    db_session.add_all([tpo, stud_user])
    await db_session.flush()

    profile = StudentProfile(user_id=stud_user.id, institution_id=inst.id, department_id=dept.id, batch_id=batch.id, roll_number=f"CS_{uid}", is_verified=True)
    db_session.add(profile)
    await db_session.flush()

    ar = AcademicRecord(student_id=profile.id, institution_id=inst.id, tenth_percentage=85.0, twelfth_percentage=85.0, current_cgpa=8.5, active_backlogs=0)
    db_session.add(ar)
    await db_session.flush()

    company = Company(legal_name=f"Global Tech {uid}", business_type="PVT_LTD", website="https://global.tech", industry="IT")
    db_session.add(company)
    await db_session.flush()

    rel = InstitutionCompanyRelationship(institution_id=inst.id, company_id=company.id, partnership_status="APPROVED", approved_by_user_id=tpo.id)
    db_session.add(rel)
    await db_session.flush()

    now = datetime.now(timezone.utc)
    drive = PlacementDrive(
        institution_id=inst.id,
        company_id=company.id,
        title=f"SWE Drive {uid}",
        drive_code=f"SE_{uid}",
        status="PUBLISHED",
        application_deadline=now + timedelta(days=10),
        withdrawal_deadline=now + timedelta(days=5),
        created_by_user_id=tpo.id,
        bond_required=False,
    )
    db_session.add(drive)
    await db_session.flush()

    pos = JobPosition(drive_id=drive.id, role_title="SDE-1", description="Backend Dev", total_ctc=10.0)
    db_session.add(pos)
    await db_session.flush()

    await db_session.commit()
    return {"inst": inst, "dept": dept, "batch": batch, "tpo": tpo, "stud_user": stud_user, "profile": profile, "drive": drive}


@pytest.mark.asyncio
async def test_drive_documents_and_bond_terms_lifecycle(client: AsyncClient, db_session: AsyncSession, setup_env):
    tpo = setup_env["tpo"]
    drive = setup_env["drive"]

    token = create_access_token(subject=str(tpo.id), role=tpo.role.value, institution_id=tpo.institution_id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Upload JD Brochure PDF
    fake_pdf = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\nxref\ntrailer<</Root 1 0 R>>\n%%EOF"
    files = {"file": ("job_description_brochure.pdf", io.BytesIO(fake_pdf), "application/pdf")}
    data = {"document_kind": "JD_BROCHURE", "title": "Official Campus JD Brochure"}

    resp = await client.post(
        f"/api/v1/drives/{drive.id}/documents",
        files=files,
        data=data,
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    doc_data = resp.json()["data"]
    assert doc_data["title"] == "Official Campus JD Brochure"
    assert doc_data["document_kind"] == "JD_BROCHURE"

    # 2. List documents
    resp_list = await client.get(f"/api/v1/drives/{drive.id}/documents", headers=headers)
    assert resp_list.status_code == 200
    docs = resp_list.json()["data"]
    assert any(d["title"] == "Official Campus JD Brochure" for d in docs)

    # 3. Download document
    doc_id = doc_data["id"]
    resp_down = await client.get(f"/api/v1/drives/{drive.id}/documents/{doc_id}/download", headers=headers)
    assert resp_down.status_code == 200
    assert resp_down.content.startswith(b"%PDF-")


@pytest.mark.asyncio
async def test_student_resume_switch_and_withdrawal_lifecycle(client: AsyncClient, db_session: AsyncSession, setup_env):
    stud_user = setup_env["stud_user"]
    student = setup_env["profile"]
    drive = setup_env["drive"]

    token = create_access_token(subject=str(stud_user.id), role=stud_user.role.value, institution_id=stud_user.institution_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Add two resumes
    doc1 = StudentDocument(
        student_id=student.id,
        institution_id=stud_user.institution_id,
        document_type="RESUME",
        title="Resume_V1.pdf",
        file_path="resumes/test_v1.pdf",
        file_size_bytes=2048,
        mime_type="application/pdf",
    )
    doc2 = StudentDocument(
        student_id=student.id,
        institution_id=stud_user.institution_id,
        document_type="RESUME",
        title="Resume_V2.pdf",
        file_path="resumes/test_v2.pdf",
        file_size_bytes=4096,
        mime_type="application/pdf",
    )
    db_session.add_all([doc1, doc2])
    await db_session.commit()
    await db_session.refresh(doc1)
    await db_session.refresh(doc2)

    # 1. Apply to drive with doc1
    resp_apply = await client.post(
        "/api/v1/applications",
        json={"drive_id": drive.id, "resume_document_id": doc1.id, "details_acknowledged": True},
        headers=headers,
    )
    assert resp_apply.status_code in [201, 200], resp_apply.text
    app_data = resp_apply.json()["data"]
    app_id = app_data["id"]
    assert app_data["resume_document_id"] == doc1.id

    # 2. Switch resume to doc2
    resp_switch = await client.post(
        f"/api/v1/applications/{app_id}/switch-resume",
        json={"resume_document_id": doc2.id},
        headers=headers,
    )
    assert resp_switch.status_code == 200, resp_switch.text
    assert resp_switch.json()["data"]["resume_document_id"] == doc2.id

    # 3. Withdraw application
    resp_withdraw = await client.post(
        f"/api/v1/applications/{app_id}/withdraw",
        json={"reason": "Decided to prepare for higher studies instead."},
        headers=headers,
    )
    assert resp_withdraw.status_code == 200
    assert resp_withdraw.json()["data"]["status"] == "WITHDRAWN"

    # 4. Re-apply reuses application and re-activates
    resp_reapply = await client.post(
        "/api/v1/applications",
        json={"drive_id": drive.id, "resume_document_id": doc2.id, "details_acknowledged": True},
        headers=headers,
    )
    assert resp_reapply.status_code == 201, resp_reapply.text
    assert resp_reapply.json()["data"]["status"] == "APPLIED"


@pytest.mark.asyncio
async def test_tpo_applicant_export_and_company_sheet_pipeline(client: AsyncClient, db_session: AsyncSession, setup_env):
    tpo = setup_env["tpo"]
    drive = setup_env["drive"]
    stud_user = setup_env["stud_user"]
    student = setup_env["profile"]

    # Student uploads resume and applies
    res_doc = StudentDocument(
        student_id=student.id,
        institution_id=stud_user.institution_id,
        document_type="RESUME",
        title="Applicant_Resume.pdf",
        file_path="resumes/applicant.pdf",
        file_size_bytes=2048,
        mime_type="application/pdf",
    )
    db_session.add(res_doc)
    await db_session.commit()

    stud_token = create_access_token(subject=str(stud_user.id), role=stud_user.role.value, institution_id=stud_user.institution_id)
    stud_headers = {"Authorization": f"Bearer {stud_token}"}
    resp_sub = await client.post(
        "/api/v1/applications",
        json={"drive_id": drive.id, "resume_document_id": res_doc.id, "details_acknowledged": True},
        headers=stud_headers,
    )
    assert resp_sub.status_code == 201, resp_sub.text

    tpo_token = create_access_token(subject=str(tpo.id), role=tpo.role.value, institution_id=tpo.institution_id)
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}

    # 1. Export candidate roster
    resp_export = await client.get(f"/api/v1/drives/{drive.id}/applicants/export", headers=tpo_headers)
    assert resp_export.status_code == 200
    assert "text/csv" in resp_export.headers.get("content-type", "")
    csv_text = resp_export.content.decode("utf-8-sig")
    assert "Roll Number" in csv_text
    assert student.roll_number in csv_text

    # 2. Dry-run company shortlist sheet upload
    sheet_content = f"Roll Number,Status\n{student.roll_number},SHORTLISTED\nINVALID_ROLL,SHORTLISTED\n"
    files = {"file": ("shortlist.csv", io.BytesIO(sheet_content.encode("utf-8")), "text/csv")}
    data = {"kind": "SHORTLIST"}

    resp_preview = await client.post(
        f"/api/v1/drives/{drive.id}/sheet-upload/preview",
        files=files,
        data=data,
        headers=tpo_headers,
    )
    assert resp_preview.status_code == 200, resp_preview.text
    preview_data = resp_preview.json()["data"]
    assert preview_data["summary"]["valid_count"] == 1
    assert preview_data["summary"]["error_count"] == 1

    # 3. Commit with apply_valid_only=True
    files = {"file": ("shortlist.csv", io.BytesIO(sheet_content.encode("utf-8")), "text/csv")}
    data_commit = {"kind": "SHORTLIST", "apply_valid_only": "true"}

    resp_commit = await client.post(
        f"/api/v1/drives/{drive.id}/sheet-upload/commit",
        files=files,
        data=data_commit,
        headers=tpo_headers,
    )
    assert resp_commit.status_code == 200, resp_commit.text
    commit_data = resp_commit.json()["data"]
    assert commit_data["summary"]["valid_count"] == 1

    # 4. Check application status is SHORTLISTED
    app_res = await client.get(f"/api/v1/applications/my", headers=stud_headers)
    assert app_res.status_code == 200
    my_apps = app_res.json()["data"]
    assert my_apps[0]["status"] == "SHORTLISTED"


@pytest.mark.asyncio
async def test_direct_shortlist_and_round_results_upload_with_xlsx_and_csv(
    client: AsyncClient, db_session: AsyncSession, setup_env
):
    tpo = setup_env["tpo"]
    drive = setup_env["drive"]
    student = setup_env["profile"]
    stud_user = setup_env["stud_user"]

    tpo_token = create_access_token(
        subject=str(tpo.id), role=tpo.role.value, institution_id=tpo.institution_id
    )
    tpo_headers = {"Authorization": f"Bearer {tpo_token}"}
    stud_token = create_access_token(
        subject=str(stud_user.id), role=stud_user.role.value, institution_id=stud_user.institution_id
    )
    stud_headers = {"Authorization": f"Bearer {stud_token}"}

    # 1. Create a headerless .xlsx file with only student roll number (matching test_result_campusdrive.xlsx)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([student.roll_number])
    excel_buf = io.BytesIO()
    wb.save(excel_buf)
    excel_buf.seek(0)

    files_excel = {
        "file": ("test_result_campusdrive.xlsx", excel_buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    }

    # Upload to /drives/{drive.id}/upload-shortlist-sheet
    resp_shortlist = await client.post(
        f"/api/v1/drives/{drive.id}/upload-shortlist-sheet",
        files=files_excel,
        headers=tpo_headers,
    )
    assert resp_shortlist.status_code == 200, resp_shortlist.text
    shortlist_data = resp_shortlist.json()["data"]
    assert shortlist_data["summary"]["valid_count"] == 1

    # Verify student application status is now SHORTLISTED
    app_check = await client.get(f"/api/v1/applications/my", headers=stud_headers)
    assert app_check.status_code == 200
    my_apps = app_check.json()["data"]
    assert len(my_apps) == 1
    assert my_apps[0]["status"] == "SHORTLISTED"

    # 2. Upload round results sheet via CSV with round_name
    csv_results = f"Roll Number,Status,Score\n{student.roll_number},PASSED,88.5\n"
    files_csv = {
        "file": ("round_scores.csv", io.BytesIO(csv_results.encode("utf-8")), "text/csv")
    }
    resp_round = await client.post(
        f"/api/v1/drives/{drive.id}/upload-round-results-sheet?round_name=Technical%20Interview%201",
        files=files_csv,
        headers=tpo_headers,
    )
    assert resp_round.status_code == 200, resp_round.text
    round_data = resp_round.json()["data"]
    assert round_data["summary"]["valid_count"] == 1

    # Verify drive status is now IN_PROGRESS
    drive_check = await client.get(f"/api/v1/drives/{drive.id}", headers=tpo_headers)
    assert drive_check.status_code == 200
    assert drive_check.json()["data"]["status"] == "IN_PROGRESS"

    # 3. Verify round counts in get_rounds
    rounds_resp = await client.get(f"/api/v1/drives/{drive.id}/rounds", headers=tpo_headers)
    assert rounds_resp.status_code == 200
    rounds_list = rounds_resp.json()["data"]
    assert len(rounds_list) >= 1
    assert rounds_list[0]["passed_count"] == 1
    assert rounds_list[0]["failed_count"] == 0

