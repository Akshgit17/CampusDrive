import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Union
import argon2
import jwt

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedException

settings = get_settings()

# Argon2id hasher configured with OWASP recommended memory-hard parameters
_hasher = argon2.PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=argon2.Type.ID,
)


def hash_password(password: str) -> str:
    # Hash plaintext password using Argon2id with random salt.
    return _hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Verify password against stored Argon2id hash.
    try:
        return _hasher.verify(hashed_password, plain_password)
    except (argon2.exceptions.VerifyMismatchError, argon2.exceptions.VerificationError, argon2.exceptions.InvalidHash):
        return False


def create_access_token(
    subject: Union[str, int],
    role: str,
    institution_id: Optional[int] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    # Issue short-lived stateless JWT access token.
    expire = datetime.now(timezone.utc) + (
        expires_delta if expires_delta else timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "institution_id": institution_id,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": secrets.token_hex(16),
    }
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Dict[str, Any]:
    # Validate and decode access token claims.
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        raise UnauthorizedException("Access token has expired", code="TOKEN_EXPIRED")
    except jwt.InvalidTokenError:
        raise UnauthorizedException("Invalid access token", code="INVALID_TOKEN")


def generate_secure_token(nbytes: int = 32) -> str:
    # Generate high-entropy token for refresh sessions and password reset links.
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    # Compute SHA-256 hex digest for indexed database lookup.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()