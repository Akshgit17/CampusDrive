from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import UserRole
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.models import User, UserSession
from app.modules.auth.schemas import UserLoginRequest, UserRegisterRequest

settings = get_settings()


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register_user(self, payload: UserRegisterRequest) -> User:
        # Prevent duplicate account registration
        existing = await self.db.execute(select(User).where(User.email == payload.email.lower()))
        if existing.scalar_one_or_none():
            raise ConflictException("An account with this email address already exists.")

        # If institution_id is not explicitly provided, attempt smart matching via institutional email domain
        inst_id = payload.institution_id
        if not inst_id and "@" in payload.email and payload.role != UserRole.RECRUITER and payload.role != UserRole.COMPANY_ADMIN:
            from app.modules.institutions.models import Institution
            domain_part = payload.email.split("@")[1].lower()
            keyword = domain_part.split(".")[0]
            matched = await self.db.execute(
                select(Institution).where(
                    (Institution.subdomain.ilike(f"%{keyword}%")) |
                    (Institution.name.ilike(f"%{keyword}%")) |
                    (Institution.code.ilike(f"%{keyword}%"))
                )
            )
            found = matched.scalars().first()
            if found:
                inst_id = found.id

        user = User(
            email=payload.email.lower(),
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            institution_id=inst_id,
            role=payload.role.value,
            is_active=True,
            is_verified=False,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)

        if payload.role == UserRole.STUDENT and inst_id:
            from app.modules.students.service import StudentService
            await StudentService.auto_provision_student_profile(self.db, user, inst_id)

        return user

    async def authenticate_user(self, payload: UserLoginRequest) -> User:
        result = await self.db.execute(select(User).where(User.email == payload.email.lower()))
        user = result.scalar_one_or_none()

        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedException("Invalid email address or password.", code="INVALID_CREDENTIALS")

        if not user.is_active:
            raise ForbiddenException("Account has been suspended. Please contact your institution administrator.")

        # Update last login timestamp
        user.last_login_at = datetime.now(timezone.utc)
        await self.db.flush()
        return user

    async def create_user_session(
        self,
        user: User,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Tuple[str, UserSession]:
        raw_refresh_token = generate_secure_token(32)
        token_hash = hash_token(raw_refresh_token)
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)

        session = UserSession(
            user_id=user.id,
            refresh_token_hash=token_hash,
            user_agent=user_agent,
            ip_address=ip_address,
            is_revoked=False,
            expires_at=expires_at,
        )
        self.db.add(session)
        await self.db.flush()
        return raw_refresh_token, session

    async def rotate_refresh_token(
        self,
        raw_refresh_token: str,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Tuple[str, str, User]:
        token_hash = hash_token(raw_refresh_token)
        result = await self.db.execute(
            select(UserSession).where(
                UserSession.refresh_token_hash == token_hash,
                UserSession.is_revoked == False,
            )
        )
        session = result.scalar_one_or_none()

        if not session:
            raise UnauthorizedException("Invalid or revoked refresh token.", code="REVOKED_TOKEN")

        expires_at = session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < datetime.now(timezone.utc):
            session.is_revoked = True
            await self.db.flush()
            raise UnauthorizedException("Refresh session has expired.", code="SESSION_EXPIRED")

        # Invalidate current session and rotate to a new one
        session.is_revoked = True

        user_result = await self.db.execute(select(User).where(User.id == session.user_id))
        user = user_result.scalar_one_or_none()
        if not user or not user.is_active:
            raise UnauthorizedException("User account is inactive.")

        new_raw_token, _ = await self.create_user_session(user, user_agent=user_agent, ip_address=ip_address)
        new_access_token = create_access_token(
            subject=user.id,
            role=user.role,
            institution_id=user.institution_id,
        )
        return new_access_token, new_raw_token, user

    async def revoke_session(self, raw_refresh_token: str) -> None:
        token_hash = hash_token(raw_refresh_token)
        await self.db.execute(
            update(UserSession)
            .where(UserSession.refresh_token_hash == token_hash)
            .values(is_revoked=True)
        )
        await self.db.flush()

    async def get_user_by_id(self, user_id: int) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()