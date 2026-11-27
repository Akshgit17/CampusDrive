import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.modules.auth.models import User, UserSession


@pytest.mark.asyncio
async def test_register_student_success(client: AsyncClient, db_session: AsyncSession):
    payload = {
        "email": "ananya.iyer@sitpune.edu.in",
        "password": "StrongPassword123!",
        "full_name": "Ananya Iyer",
        "phone_number": "+919876543210",
        "institution_id": 1,
        "role": "STUDENT",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201

    body = response.json()
    assert body["success"] is True
    assert "access_token" in body["data"]
    assert body["data"]["user"]["email"] == "ananya.iyer@sitpune.edu.in"
    assert body["data"]["user"]["role"] == "STUDENT"
    assert "password" not in str(body)

    # Verify refresh token cookie was set
    assert "campusdrive_refresh_token" in response.cookies


@pytest.mark.asyncio
async def test_register_duplicate_email_fails(client: AsyncClient):
    payload = {
        "email": "duplicate.user@sitpune.edu.in",
        "password": "SecurePassword123!",
        "full_name": "Duplicate User",
        "role": "STUDENT",
    }
    res1 = await client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    # Second registration with same email must fail with 409 Conflict
    res2 = await client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 409
    assert res2.json()["success"] is False
    assert res2.json()["error"]["code"] == "CONFLICT_ERROR"


@pytest.mark.asyncio
async def test_login_success_and_invalid_credentials(client: AsyncClient):
    # Register user first
    register_payload = {
        "email": "rohan.mehta@sitpune.edu.in",
        "password": "CorrectPassword123!",
        "full_name": "Rohan Mehta",
        "role": "STUDENT",
    }
    await client.post("/api/v1/auth/register", json=register_payload)

    # Test valid login
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "rohan.mehta@sitpune.edu.in", "password": "CorrectPassword123!"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["success"] is True
    assert "access_token" in login_res.json()["data"]

    # Test invalid password
    bad_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "rohan.mehta@sitpune.edu.in", "password": "WrongPassword!"},
    )
    assert bad_res.status_code == 401
    assert bad_res.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_token_refresh_rotation(client: AsyncClient):
    payload = {
        "email": "priya.sharma@sitpune.edu.in",
        "password": "Password123!",
        "full_name": "Priya Sharma",
        "role": "STUDENT",
    }
    reg_res = await client.post("/api/v1/auth/register", json=payload)
    initial_refresh_token = reg_res.cookies.get("campusdrive_refresh_token")
    assert initial_refresh_token is not None

    # Call /refresh with the cookie
    refresh_res = await client.post(
        "/api/v1/auth/refresh",
        cookies={"campusdrive_refresh_token": initial_refresh_token},
    )
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()["data"]

    new_refresh_token = refresh_res.cookies.get("campusdrive_refresh_token")
    assert new_refresh_token is not None
    assert new_refresh_token != initial_refresh_token

    # Re-using the old refresh token must be rejected
    reuse_res = await client.post(
        "/api/v1/auth/refresh",
        cookies={"campusdrive_refresh_token": initial_refresh_token},
    )
    assert reuse_res.status_code == 401
    assert reuse_res.json()["error"]["code"] == "REVOKED_TOKEN"


@pytest.mark.asyncio
async def test_get_me_authenticated_and_unauthenticated(client: AsyncClient):
    payload = {
        "email": "tpo.officer@sitpune.edu.in",
        "password": "TpoPassword123!",
        "full_name": "Sanjay Patil",
        "role": "PLACEMENT_OFFICER",
    }
    reg_res = await client.post("/api/v1/auth/register", json=payload)
    access_token = reg_res.json()["data"]["access_token"]

    # Request /me with valid Bearer token
    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_res.status_code == 200
    me_data = me_res.json()["data"]
    assert me_data["email"] == "tpo.officer@sitpune.edu.in"
    assert me_data["role"] == "PLACEMENT_OFFICER"
    assert "invite:companies" in me_data["permissions"]
    assert "manage:drives" in me_data["permissions"]

    # Request without token fails
    unauth_res = await client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_session(client: AsyncClient):
    payload = {
        "email": "logout.test@sitpune.edu.in",
        "password": "Password123!",
        "full_name": "Logout Tester",
        "role": "STUDENT",
    }
    reg_res = await client.post("/api/v1/auth/register", json=payload)
    access_token = reg_res.json()["data"]["access_token"]
    refresh_token = reg_res.cookies.get("campusdrive_refresh_token")

    # Logout
    logout_res = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_token}"},
        cookies={"campusdrive_refresh_token": refresh_token},
    )
    assert logout_res.status_code == 200

    # Attempting to refresh with the logged-out token must fail
    refresh_after_logout = await client.post(
        "/api/v1/auth/refresh",
        cookies={"campusdrive_refresh_token": refresh_token},
    )
    assert refresh_after_logout.status_code == 401


@pytest.mark.asyncio
async def test_role_guard_blocks_unauthorized_role(client: AsyncClient):
    from fastapi import Depends
    from app.main import app
    from app.modules.auth.dependencies import require_roles

    # Add a temporary test endpoint guarded by PLACEMENT_OFFICER
    @app.get("/api/v1/test-officer-only")
    async def officer_only_endpoint(user=Depends(require_roles(UserRole.PLACEMENT_OFFICER))):
        return {"success": True, "message": "Welcome officer"}

    # Register a student
    payload = {
        "email": "student.rolecheck@sitpune.edu.in",
        "password": "Password123!",
        "full_name": "Student Rolecheck",
        "role": "STUDENT",
    }
    reg_res = await client.post("/api/v1/auth/register", json=payload)
    student_token = reg_res.json()["data"]["access_token"]

    # Student attempting to access officer-only endpoint must get 403
    forbidden_res = await client.get(
        "/api/v1/test-officer-only",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert forbidden_res.status_code == 403
    assert forbidden_res.json()["error"]["code"] == "INSUFFICIENT_PERMISSIONS"