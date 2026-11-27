from typing import Callable, List
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.permissions import UserRole
from app.core.security import decode_access_token
from app.database.session import get_db
from app.modules.auth.models import User
from app.modules.auth.service import AuthService

security_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    raw_token = None
    if credentials and credentials.credentials:
        raw_token = credentials.credentials
    else:
        raw_token = request.query_params.get("token")

    if not raw_token:
        raise UnauthorizedException("Authentication token is required.", code="MISSING_TOKEN")

    payload = decode_access_token(raw_token)
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException("Token payload missing subject identifier.", code="INVALID_PAYLOAD")

    auth_service = AuthService(db)
    user = await auth_service.get_user_by_id(int(user_id))

    if not user:
        raise UnauthorizedException("User associated with token no longer exists.", code="USER_NOT_FOUND")

    if not user.is_active:
        raise ForbiddenException("Account has been deactivated.", code="ACCOUNT_INACTIVE")

    return user


def require_roles(*allowed_roles: UserRole) -> Callable:
    # Role-based route guard dependency.
    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        allowed_role_values = [r.value for r in allowed_roles]
        if current_user.role not in allowed_role_values:
            raise ForbiddenException(
                f"Access denied. Requires one of roles: {', '.join(allowed_role_values)}",
                code="INSUFFICIENT_PERMISSIONS",
            )
        return current_user

    return role_checker