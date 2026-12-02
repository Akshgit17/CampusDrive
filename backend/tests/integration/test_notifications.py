from datetime import date, datetime, timedelta, timezone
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
    Institution,
)
from app.modules.notifications.models import (
    Announcement,
    AnnouncementTarget,
    Notification,
    NotificationDelivery,
)
from app.modules.notifications.service import create_notification
from app.modules.students.models import AcademicRecord, StudentDocument, StudentProfile


@pytest.fixture
async def setup_notifications_test_environment(db_session: AsyncSession):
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

    # 2. Departments: CSE & ECE
    dept_cse = Department(institution_id=inst.id, name="Computer Science", code="CSE", is_active=True)
    dept_ece = Department(institution_id=inst.id, name="Electronics & Communication", code="ECE", is_active=True)
    db_session.add_all([dept_cse, dept_ece])
    await db_session.flush()

    prog_cse = DegreeProgram(department_id=dept_cse.id, institution_id=inst.id, name="B.Tech CSE")
    prog_ece = DegreeProgram(department_id=dept_ece.id, institution_id=inst.id, name="B.Tech ECE")
    db_session.add_all([prog_cse, prog_ece])
    await db_session.flush()

    batch_cse = AcademicBatch(institution_id=inst.id, degree_program_id=prog_cse.id, graduation_year=2026, batch_name="B.Tech CSE 2026")
    batch_ece = AcademicBatch(institution_id=inst.id, degree_program_id=prog_ece.id, graduation_year=2026, batch_name="B.Tech ECE 2026")
    db_session.add_all([batch_cse, batch_ece])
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
    stud_cse_user = User(
        email="rahul@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Rahul Sharma",
        role=UserRole.STUDENT,
        institution_id=inst.id,
        is_active=True,
    )
    stud_ece_user = User(
        email="sneha@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Sneha Rao",
        role=UserRole.STUDENT,
        institution_id=inst.id,
        is_active=True,
    )
    recruiter_user = User(
        email="recruiter.john@apexcorp.com",
        password_hash=pwd_hash,
        full_name="John Recruiter",
        role=UserRole.RECRUITER,
        institution_id=inst.id,
        is_active=True,
    )
    db_session.add_all([tpo_user, stud_cse_user, stud_ece_user, recruiter_user])
    await db_session.flush()

    # Profiles
    prof_cse = StudentProfile(user_id=stud_cse_user.id, institution_id=inst.id, department_id=dept_cse.id, batch_id=batch_cse.id, roll_number="2026CSE001", is_verified=True)
    prof_ece = StudentProfile(user_id=stud_ece_user.id, institution_id=inst.id, department_id=dept_ece.id, batch_id=batch_ece.id, roll_number="2026ECE001", is_verified=True)
    db_session.add_all([prof_cse, prof_ece])
    await db_session.flush()

    rec_cse = AcademicRecord(student_id=prof_cse.id, institution_id=inst.id, tenth_percentage=90.0, twelfth_percentage=88.0, current_cgpa=8.5, active_backlogs=0, historical_backlogs=0)
    rec_ece = AcademicRecord(student_id=prof_ece.id, institution_id=inst.id, tenth_percentage=85.0, twelfth_percentage=84.0, current_cgpa=8.2, active_backlogs=0, historical_backlogs=0)
    db_session.add_all([rec_cse, rec_ece])
    await db_session.commit()

    yield {
        "inst": inst,
        "tpo": tpo_user,
        "dept_cse": dept_cse,
        "dept_ece": dept_ece,
        "batch_cse": batch_cse,
        "batch_ece": batch_ece,
        "stud_cse": prof_cse,
        "stud_cse_user": stud_cse_user,
        "stud_ece": prof_ece,
        "stud_ece_user": stud_ece_user,
        "recruiter": recruiter_user,
    }

    # Teardown
    await db_session.execute(delete(NotificationDelivery))
    await db_session.execute(delete(Notification))
    await db_session.execute(delete(AnnouncementTarget))
    await db_session.execute(delete(Announcement))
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
async def test_in_app_notification_lifecycle(
    client: AsyncClient,
    db_session: AsyncSession,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    rahul_headers = await get_auth_headers_for(client, env["stud_cse_user"].email, env["inst"].subdomain)

    # 1. Create notification for Rahul
    await create_notification(
        db=db_session,
        user_id=env["stud_cse_user"].id,
        title="Interview Scheduled",
        message="Your Technical Interview for Apex Tech is confirmed for tomorrow 10:00 AM.",
        category="INTERVIEW",
        action_url="/interviews/my-schedule",
        institution_id=env["inst"].id,
    )

    # 2. Rahul views notifications
    list_res = await client.get("/api/v1/notifications", headers=rahul_headers)
    assert list_res.status_code == 200
    data = list_res.json()["data"]
    assert data["unread_count"] == 1
    assert data["total_count"] == 1
    notif = data["notifications"][0]
    assert notif["title"] == "Interview Scheduled"
    assert notif["category"] == "INTERVIEW"
    assert notif["is_read"] is False
    notif_id = notif["id"]

    # 3. Mark notification as read
    read_res = await client.put(f"/api/v1/notifications/{notif_id}/read", headers=rahul_headers)
    assert read_res.status_code == 200
    assert read_res.json()["data"]["is_read"] is True
    assert read_res.json()["data"]["read_at"] is not None

    # 4. Verify unread count decreases
    list_res_after = await client.get("/api/v1/notifications", headers=rahul_headers)
    assert list_res_after.json()["data"]["unread_count"] == 0


@pytest.mark.asyncio
async def test_mark_all_notifications_read(
    client: AsyncClient,
    db_session: AsyncSession,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    rahul_headers = await get_auth_headers_for(client, env["stud_cse_user"].email, env["inst"].subdomain)

    # Create 3 notifications
    for i in range(1, 4):
        await create_notification(
            db=db_session,
            user_id=env["stud_cse_user"].id,
            title=f"Drive Alert #{i}",
            message=f"Application update #{i}",
            category="DRIVE_ALERT",
            institution_id=env["inst"].id,
        )

    # Verify 3 unread
    init_res = await client.get("/api/v1/notifications", headers=rahul_headers)
    assert init_res.json()["data"]["unread_count"] == 3

    # Mark all read
    read_all_res = await client.put("/api/v1/notifications/read-all", headers=rahul_headers)
    assert read_all_res.status_code == 200
    assert read_all_res.json()["data"]["marked_read_count"] == 3

    # Verify 0 unread
    after_res = await client.get("/api/v1/notifications", headers=rahul_headers)
    assert after_res.json()["data"]["unread_count"] == 0


@pytest.mark.asyncio
async def test_publish_announcement_and_broadcast_notifications(
    client: AsyncClient,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud_cse_user"].email, env["inst"].subdomain)
    sneha_headers = await get_auth_headers_for(client, env["stud_ece_user"].email, env["inst"].subdomain)

    # 1. TPO publishes campus-wide announcement with notification broadcast
    ann_res = await client.post(
        "/api/v1/announcements",
        json={
            "title": "Placement Season 2026 Orientation",
            "content": "All students must attend the campus placement orientation in the Main Auditorium on Monday at 10 AM.",
            "category": "EVENT",
            "is_pinned": True,
            "target_type": "ALL",
            "broadcast_notification": True,
        },
        headers=tpo_headers,
    )
    assert ann_res.status_code == 201
    ann_data = ann_res.json()["data"]
    assert ann_data["title"] == "Placement Season 2026 Orientation"
    assert ann_data["is_pinned"] is True
    assert ann_data["author_name"] == "SIT Placement Officer"

    # 2. Both Rahul (CSE) and Sneha (ECE) receive in-app notifications
    r_notif = (await client.get("/api/v1/notifications", headers=rahul_headers)).json()["data"]
    assert r_notif["unread_count"] >= 1
    assert any("Orientation" in n["title"] for n in r_notif["notifications"])

    s_notif = (await client.get("/api/v1/notifications", headers=sneha_headers)).json()["data"]
    assert s_notif["unread_count"] >= 1
    assert any("Orientation" in n["title"] for n in s_notif["notifications"])


@pytest.mark.asyncio
async def test_announcement_department_targeting_and_scoping(
    client: AsyncClient,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud_cse_user"].email, env["inst"].subdomain)
    sneha_headers = await get_auth_headers_for(client, env["stud_ece_user"].email, env["inst"].subdomain)

    # 1. TPO publishes announcement targeted strictly to CSE department
    cse_ann_res = await client.post(
        "/api/v1/announcements",
        json={
            "title": "Google Cloud Workshop for CSE",
            "content": "Specialized distributed systems and Kubernetes training for computer science seniors.",
            "category": "DRIVE_UPDATE",
            "is_pinned": False,
            "target_type": "DEPARTMENT",
            "target_department_ids": [env["dept_cse"].id],
            "broadcast_notification": True,
        },
        headers=tpo_headers,
    )
    assert cse_ann_res.status_code == 201
    cse_ann_id = cse_ann_res.json()["data"]["id"]

    # 2. Rahul (CSE) can see the announcement in list and detail
    r_list = await client.get("/api/v1/announcements", headers=rahul_headers)
    assert r_list.status_code == 200
    assert any(a["id"] == cse_ann_id for a in r_list.json()["data"])

    r_get = await client.get(f"/api/v1/announcements/{cse_ann_id}", headers=rahul_headers)
    assert r_get.status_code == 200
    assert r_get.json()["data"]["title"] == "Google Cloud Workshop for CSE"

    # 3. Sneha (ECE) does NOT see the CSE announcement in list
    s_list = await client.get("/api/v1/announcements", headers=sneha_headers)
    assert s_list.status_code == 200
    assert not any(a["id"] == cse_ann_id for a in s_list.json()["data"])

    # 4. Sneha is blocked with 403 when trying to access directly
    s_get = await client.get(f"/api/v1/announcements/{cse_ann_id}", headers=sneha_headers)
    assert s_get.status_code == 403
    assert "not intended for your department" in s_get.json()["error"]["message"]


@pytest.mark.asyncio
async def test_announcement_pinned_ordering(
    client: AsyncClient,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)
    rahul_headers = await get_auth_headers_for(client, env["stud_cse_user"].email, env["inst"].subdomain)

    # 1. Create older unpinned announcement
    await client.post(
        "/api/v1/announcements",
        json={"title": "General Library Hours", "content": "Notice about campus library timings.", "is_pinned": False, "target_type": "ALL"},
        headers=tpo_headers,
    )

    # 2. Create pinned urgent announcement
    await client.post(
        "/api/v1/announcements",
        json={"title": "CRITICAL: Policy Attestation Required", "content": "All students must sign policy attestation.", "is_pinned": True, "target_type": "ALL"},
        headers=tpo_headers,
    )

    # 3. Verify pinned announcement appears first in list
    list_res = await client.get("/api/v1/announcements", headers=rahul_headers)
    assert list_res.status_code == 200
    items = list_res.json()["data"]
    assert items[0]["is_pinned"] is True
    assert "CRITICAL" in items[0]["title"]


@pytest.mark.asyncio
async def test_announcement_update_and_deletion(
    client: AsyncClient,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    tpo_headers = await get_auth_headers_for(client, env["tpo"].email, env["inst"].subdomain)

    # 1. Create announcement
    res = await client.post(
        "/api/v1/announcements",
        json={"title": "Hackathon Registration", "content": "Register by Friday.", "target_type": "ALL"},
        headers=tpo_headers,
    )
    ann_id = res.json()["data"]["id"]

    # 2. Update announcement
    up_res = await client.put(
        f"/api/v1/announcements/{ann_id}",
        json={"title": "Hackathon Registration - EXTENDED", "is_pinned": True},
        headers=tpo_headers,
    )
    assert up_res.status_code == 200
    assert up_res.json()["data"]["title"] == "Hackathon Registration - EXTENDED"
    assert up_res.json()["data"]["is_pinned"] is True

    # 3. Delete announcement
    del_res = await client.delete(f"/api/v1/announcements/{ann_id}", headers=tpo_headers)
    assert del_res.status_code == 200

    # 4. Verify 404
    get_res = await client.get(f"/api/v1/announcements/{ann_id}", headers=tpo_headers)
    assert get_res.status_code == 404


@pytest.mark.asyncio
async def test_role_enforcement_for_announcements(
    client: AsyncClient,
    setup_notifications_test_environment: dict,
):
    env = setup_notifications_test_environment
    rahul_headers = await get_auth_headers_for(client, env["stud_cse_user"].email, env["inst"].subdomain)
    recruiter_headers = await get_auth_headers_for(client, env["recruiter"].email, env["inst"].subdomain)

    # 1. Student cannot create announcement (403)
    stud_res = await client.post(
        "/api/v1/announcements",
        json={"title": "Student Post", "content": "Hello World", "target_type": "ALL"},
        headers=rahul_headers,
    )
    assert stud_res.status_code == 403

    # 2. Recruiter cannot create official campus announcement (403)
    rec_res = await client.post(
        "/api/v1/announcements",
        json={"title": "Company Post", "content": "Come apply", "target_type": "ALL"},
        headers=recruiter_headers,
    )
    assert rec_res.status_code == 403