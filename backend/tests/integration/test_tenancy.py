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


@pytest.fixture
async def setup_tenants_and_users(db_session: AsyncSession):
    # Setup two distinct institutions and their corresponding admins/users.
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

    # Password hash
    pwd_hash = hash_password("SecurePass123!")

    # Super Admin
    super_admin = User(
        email="superadmin@campusdrive.internal",
        password_hash=pwd_hash,
        full_name="Platform Administrator",
        role=UserRole.SUPER_ADMIN.value,
        institution_id=None,
        is_active=True,
        is_verified=True,
    )

    # SIT Admin
    sit_admin = User(
        email="admin@sit.edu.in",
        password_hash=pwd_hash,
        full_name="SIT College Admin",
        role=UserRole.INSTITUTION_ADMIN.value,
        institution_id=inst_a.id,
        is_active=True,
        is_verified=True,
    )

    # MITWPU Admin
    mit_admin = User(
        email="admin@mitwpu.edu.in",
        password_hash=pwd_hash,
        full_name="MITWPU College Admin",
        role=UserRole.INSTITUTION_ADMIN.value,
        institution_id=inst_b.id,
        is_active=True,
        is_verified=True,
    )

    # SIT Student
    sit_student = User(
        email="student@sit.edu.in",
        password_hash=pwd_hash,
        full_name="Ananya SIT Student",
        role=UserRole.STUDENT.value,
        institution_id=inst_a.id,
        is_active=True,
        is_verified=True,
    )

    db_session.add_all([super_admin, sit_admin, mit_admin, sit_student])
    await db_session.commit()

    yield {
        "inst_a": inst_a,
        "inst_b": inst_b,
        "super_admin": super_admin,
        "sit_admin": sit_admin,
        "mit_admin": mit_admin,
        "sit_student": sit_student,
    }

    # Teardown: clean up all inserted entities to keep tests hermetic
    await db_session.execute(delete(UserSession))
    await db_session.execute(delete(FacultyDepartmentMapping))
    await db_session.execute(delete(AcademicBatch))
    await db_session.execute(delete(DegreeProgram))
    await db_session.execute(delete(Department))
    await db_session.execute(delete(InstitutionSettings))
    await db_session.execute(delete(User))
    await db_session.execute(delete(Institution))
    await db_session.commit()


async def login_and_get_token(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass123!"},
    )
    assert res.status_code == 200
    return res.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_super_admin_can_onboard_institution(client: AsyncClient, setup_tenants_and_users: dict):
    token = await login_and_get_token(client, setup_tenants_and_users["super_admin"].email)
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "name": "Coimbatore Institute of Technology",
        "code": "CIT",
        "subdomain": "cit",
        "seat_limit": 2500,
        "subscription_tier": "ENTERPRISE",
        "primary_color": "#10B981",
    }
    response = await client.post("/api/v1/institutions", json=payload, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["code"] == "CIT"
    assert body["data"]["subdomain"] == "cit"


@pytest.mark.asyncio
async def test_duplicate_code_or_subdomain_rejected(client: AsyncClient, setup_tenants_and_users: dict):
    token = await login_and_get_token(client, setup_tenants_and_users["super_admin"].email)
    headers = {"Authorization": f"Bearer {token}"}

    # Attempt duplicate code "SIT"
    res1 = await client.post(
        "/api/v1/institutions",
        json={"name": "Duplicate SIT", "code": "SIT", "subdomain": "sit2"},
        headers=headers,
    )
    assert res1.status_code == 409

    # Attempt duplicate subdomain "sit"
    res2 = await client.post(
        "/api/v1/institutions",
        json={"name": "Another SIT", "code": "SIT_NEW", "subdomain": "sit"},
        headers=headers,
    )
    assert res2.status_code == 409


@pytest.mark.asyncio
async def test_resolve_branding_by_subdomain_public(client: AsyncClient, setup_tenants_and_users: dict):
    res = await client.get("/api/v1/institutions/by-subdomain/sit")
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["code"] == "SIT"
    assert data["primary_color"] == "#2E5BFF"

    res_missing = await client.get("/api/v1/institutions/by-subdomain/unknown-college")
    assert res_missing.status_code == 404


@pytest.mark.asyncio
async def test_tenant_context_and_settings(client: AsyncClient, setup_tenants_and_users: dict):
    token = await login_and_get_token(client, setup_tenants_and_users["sit_admin"].email)
    headers = {"Authorization": f"Bearer {token}"}

    # Get current institution
    res = await client.get("/api/v1/institutions/current", headers=headers)
    assert res.status_code == 200
    assert res.json()["data"]["code"] == "SIT"

    # Get settings
    settings_res = await client.get("/api/v1/institutions/settings", headers=headers)
    assert settings_res.status_code == 200
    assert settings_res.json()["data"]["academic_year_current"] == "2025-26"

    # Update settings
    update_res = await client.put(
        "/api/v1/institutions/settings",
        json={"academic_year_current": "2026-27", "max_active_applications_per_student": 3},
        headers=headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["data"]["academic_year_current"] == "2026-27"
    assert update_res.json()["data"]["max_active_applications_per_student"] == 3


@pytest.mark.asyncio
async def test_cross_tenant_department_isolation(client: AsyncClient, setup_tenants_and_users: dict):
    sit_token = await login_and_get_token(client, setup_tenants_and_users["sit_admin"].email)
    mit_token = await login_and_get_token(client, setup_tenants_and_users["mit_admin"].email)

    sit_headers = {"Authorization": f"Bearer {sit_token}"}
    mit_headers = {"Authorization": f"Bearer {mit_token}"}

    # SIT admin creates "CSE"
    res_sit = await client.post(
        "/api/v1/departments",
        json={"name": "Computer Science and Engineering", "code": "CSE"},
        headers=sit_headers,
    )
    assert res_sit.status_code == 201

    # MIT admin creates "CSE" in MITWPU - must SUCCEED because code uniqueness is per-institution
    res_mit = await client.post(
        "/api/v1/departments",
        json={"name": "Computer Science and Engineering", "code": "CSE"},
        headers=mit_headers,
    )
    assert res_mit.status_code == 201

    # SIT admin attempting duplicate "CSE" inside SIT must FAIL (409)
    res_sit_dup = await client.post(
        "/api/v1/departments",
        json={"name": "Computer Science 2", "code": "CSE"},
        headers=sit_headers,
    )
    assert res_sit_dup.status_code == 409

    # SIT admin listing departments should only see SIT departments
    list_sit = await client.get("/api/v1/departments", headers=sit_headers)
    assert list_sit.status_code == 200
    sit_depts = list_sit.json()["data"]
    assert len(sit_depts) == 1
    assert sit_depts[0]["institution_id"] == setup_tenants_and_users["inst_a"].id


@pytest.mark.asyncio
async def test_degree_program_and_batch_isolation(client: AsyncClient, setup_tenants_and_users: dict):
    sit_token = await login_and_get_token(client, setup_tenants_and_users["sit_admin"].email)
    mit_token = await login_and_get_token(client, setup_tenants_and_users["mit_admin"].email)

    sit_headers = {"Authorization": f"Bearer {sit_token}"}
    mit_headers = {"Authorization": f"Bearer {mit_token}"}

    # Create SIT department
    dept_res = await client.post(
        "/api/v1/departments",
        json={"name": "Electronics & Communication", "code": "ECE"},
        headers=sit_headers,
    )
    dept_id = dept_res.json()["data"]["id"]

    # Create SIT degree program
    prog_res = await client.post(
        "/api/v1/programs",
        json={"department_id": dept_id, "name": "B.Tech ECE", "graduation_level": "UNDERGRADUATE", "duration_years": 4},
        headers=sit_headers,
    )
    assert prog_res.status_code == 201
    prog_id = prog_res.json()["data"]["id"]

    # MIT admin attempts to create batch referencing SIT program ID -> must fail with 404
    mit_batch_tamper = await client.post(
        "/api/v1/batches",
        json={"degree_program_id": prog_id, "graduation_year": 2026, "batch_name": "Batch 2026 ECE"},
        headers=mit_headers,
    )
    assert mit_batch_tamper.status_code == 404

    # SIT admin creates batch successfully
    sit_batch = await client.post(
        "/api/v1/batches",
        json={"degree_program_id": prog_id, "graduation_year": 2026, "batch_name": "Batch 2026 ECE"},
        headers=sit_headers,
    )
    assert sit_batch.status_code == 201
    assert sit_batch.json()["data"]["batch_name"] == "Batch 2026 ECE"


@pytest.mark.asyncio
async def test_suspended_institution_blocks_access(
    client: AsyncClient, setup_tenants_and_users: dict, db_session: AsyncSession
):
    # Suspend SIT institution
    sit_inst = setup_tenants_and_users["inst_a"]
    sit_inst.status = "SUSPENDED"
    await db_session.commit()

    sit_token = await login_and_get_token(client, setup_tenants_and_users["sit_admin"].email)
    headers = {"Authorization": f"Bearer {sit_token}"}

    # Accessing current tenant or departments must return 403 with TENANT_SUSPENDED
    res = await client.get("/api/v1/institutions/current", headers=headers)
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "TENANT_SUSPENDED"

    res_depts = await client.get("/api/v1/departments", headers=headers)
    assert res_depts.status_code == 403
    assert res_depts.json()["error"]["code"] == "TENANT_SUSPENDED"


@pytest.mark.asyncio
async def test_role_enforcement_for_department_creation(client: AsyncClient, setup_tenants_and_users: dict):
    student_token = await login_and_get_token(client, setup_tenants_and_users["sit_student"].email)
    headers = {"Authorization": f"Bearer {student_token}"}

    # Student cannot create department (requires ADMIN)
    res = await client.post(
        "/api/v1/departments",
        json={"name": "Unauthorized Dept", "code": "UNAUTH"},
        headers=headers,
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "INSUFFICIENT_PERMISSIONS"