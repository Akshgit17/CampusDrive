from typing import Optional
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedException
from app.core.permissions import ROLE_PERMISSIONS, UserRole
from app.core.security import create_access_token
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.auth.schemas import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse
from app.modules.auth.service import AuthService
from app.shared.serializers import StandardResponse

settings = get_settings()

router = APIRouter(prefix="/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "campusdrive_refresh_token"


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=False,  # Set to True when SSL/HTTPS is active in production
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        path="/api/v1/auth",
    )


@router.post(
    "/register",
    response_model=StandardResponse[TokenResponse],
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: UserRegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    user = await service.register_user(payload)

    # Issue session tokens
    user_agent = request.headers.get("user-agent")
    client_ip = request.client.host if request.client else None
    raw_refresh_token, _ = await service.create_user_session(user, user_agent=user_agent, ip_address=client_ip)

    _set_refresh_cookie(response, raw_refresh_token)

    access_token = create_access_token(
        subject=user.id,
        role=user.role,
        institution_id=user.institution_id,
    )

    return StandardResponse(
        data=TokenResponse(
            access_token=access_token,
            expires_in_minutes=settings.access_token_expire_minutes,
            user=UserResponse.model_validate(user),
        )
    )


@router.post("/login", response_model=StandardResponse[TokenResponse])
async def login(
    payload: UserLoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    user = await service.authenticate_user(payload)

    user_agent = request.headers.get("user-agent")
    client_ip = request.client.host if request.client else None
    raw_refresh_token, _ = await service.create_user_session(user, user_agent=user_agent, ip_address=client_ip)

    _set_refresh_cookie(response, raw_refresh_token)

    access_token = create_access_token(
        subject=user.id,
        role=user.role,
        institution_id=user.institution_id,
    )

    return StandardResponse(
        data=TokenResponse(
            access_token=access_token,
            expires_in_minutes=settings.access_token_expire_minutes,
            user=UserResponse.model_validate(user),
        )
    )


@router.post("/refresh", response_model=StandardResponse[TokenResponse])
async def refresh_tokens(
    request: Request,
    response: Response,
    campusdrive_refresh_token: Optional[str] = Cookie(None, alias=REFRESH_COOKIE_NAME),
    x_refresh_token: Optional[str] = Header(None, alias="X-Refresh-Token"),
    db: AsyncSession = Depends(get_db),
):
    # Support cookie or fallback header
    token = campusdrive_refresh_token or x_refresh_token
    if not token:
        raise UnauthorizedException("Refresh token cookie or header missing.", code="NO_REFRESH_TOKEN")

    service = AuthService(db)
    user_agent = request.headers.get("user-agent")
    client_ip = request.client.host if request.client else None

    new_access_token, new_refresh_token, user = await service.rotate_refresh_token(
        raw_refresh_token=token,
        user_agent=user_agent,
        ip_address=client_ip,
    )

    _set_refresh_cookie(response, new_refresh_token)

    return StandardResponse(
        data=TokenResponse(
            access_token=new_access_token,
            expires_in_minutes=settings.access_token_expire_minutes,
            user=UserResponse.model_validate(user),
        )
    )


@router.post("/logout", response_model=StandardResponse[dict])
async def logout(
    response: Response,
    campusdrive_refresh_token: Optional[str] = Cookie(None, alias=REFRESH_COOKIE_NAME),
    x_refresh_token: Optional[str] = Header(None, alias="X-Refresh-Token"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    token = campusdrive_refresh_token or x_refresh_token
    if token:
        service = AuthService(db)
        await service.revoke_session(token)

    _clear_refresh_cookie(response)
    return StandardResponse(data={"message": "Logged out successfully"})


@router.get("/me", response_model=StandardResponse[dict])
async def get_me(current_user: User = Depends(get_current_user)):
    role_enum = UserRole(current_user.role) if current_user.role in [r.value for r in UserRole] else None
    permissions = [p.value for p in ROLE_PERMISSIONS.get(role_enum, set())] if role_enum else []

    user_data = UserResponse.model_validate(current_user).model_dump()
    user_data["permissions"] = sorted(permissions)

    return StandardResponse(data=user_data)