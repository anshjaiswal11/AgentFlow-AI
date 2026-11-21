"""
Auth service — business logic for user management and JWT handling.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
import bcrypt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.schemas import TokenData, UserCreate, UserResponse
from app.config import settings

def hash_password(plain: str) -> str:
    """Return bcrypt hash of plain password (safely truncated to 72 bytes)."""
    pwd_bytes = plain.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Return True when plain matches the stored hashed password."""
    try:
        pwd_bytes = plain.encode("utf-8")[:72]
        return bcrypt.checkpw(pwd_bytes, hashed.encode("utf-8"))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# User CRUD
# ---------------------------------------------------------------------------


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    """Fetch a User by email; returns None when not found."""
    result = await db.execute(select(User).where(User.email == email))
    return result.scalars().first()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
    """Fetch a User by primary-key UUID; returns None when not found."""
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalars().first()


async def get_user_by_username(db: AsyncSession, username: str) -> Optional[User]:
    """Fetch a User by username; returns None when not found."""
    result = await db.execute(select(User).where(User.username == username))
    return result.scalars().first()


async def get_or_create_default_user(db: AsyncSession) -> User:
    """Return default workspace user, creating one if not present."""
    default_email = "workspace@agentflow.ai"
    user = await get_user_by_email(db, default_email)
    if user is None:
        user = User(
            email=default_email,
            username="default_user",
            hashed_password=hash_password("AgentFlow2026!"),
            is_active=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user


async def create_user(db: AsyncSession, user_create: UserCreate) -> UserResponse:
    """
    Hash password, persist the new User, and return a UserResponse.

    Raises ValueError when the email or username is already taken.
    """
    if await get_user_by_email(db, user_create.email):
        raise ValueError("A user with this email already exists.")
    if await get_user_by_username(db, user_create.username):
        raise ValueError("A user with this username already exists.")

    db_user = User(
        email=user_create.email,
        username=user_create.username,
        hashed_password=hash_password(user_create.password),
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return UserResponse.model_validate(db_user)


async def authenticate_user(
    db: AsyncSession, email: str, password: str
) -> Optional[User]:
    """
    Return the User if credentials are valid, otherwise None.

    Performs a constant-time password check even when the user does not exist
    to avoid timing-based user-enumeration attacks.
    """
    user = await get_user_by_email(db, email)
    # Always run verify_password to prevent timing attacks.
    candidate_hash = user.hashed_password if user else _pwd_context.hash("dummy")
    if not verify_password(password, candidate_hash):
        return None
    if user is None:
        return None
    return user


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

_ALGORITHM = "HS256"
_ACCESS_TOKEN_EXPIRE_MINUTES = 30
_REFRESH_TOKEN_EXPIRE_DAYS = 7


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Encode a JWT access token.

    *data* must include ``sub`` (string user UUID) and ``email``.
    """
    payload = data.copy()
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(minutes=_ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload.update({"exp": expire, "type": "access"})
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=_ALGORITHM)


def create_refresh_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Encode a JWT refresh token.

    Refresh tokens live longer and carry a ``"type": "refresh"`` claim so
    they cannot be misused as access tokens.
    """
    payload = data.copy()
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(days=_REFRESH_TOKEN_EXPIRE_DAYS)
    )
    payload.update({"exp": expire, "type": "refresh"})
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=_ALGORITHM)


def verify_token(token: str, expected_type: str = "access") -> TokenData:
    """
    Decode and validate a JWT.

    Raises ``jose.JWTError`` on any validation failure (expired, wrong type,
    invalid signature, missing claims).
    """
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[_ALGORITHM])

    token_type: str = payload.get("type", "")
    if token_type != expected_type:
        raise JWTError(f"Expected token type '{expected_type}', got '{token_type}'")

    sub: Optional[str] = payload.get("sub")
    email: Optional[str] = payload.get("email")
    if sub is None or email is None:
        raise JWTError("Token is missing required claims (sub, email)")

    try:
        user_id = uuid.UUID(sub)
    except ValueError as exc:
        raise JWTError("Token 'sub' is not a valid UUID") from exc

    return TokenData(user_id=user_id, email=email)


def build_token_pair(user: User) -> dict:
    """
    Convenience helper — build the access + refresh JWT pair for *user*.

    Returns a dict suitable for constructing a ``Token`` schema.
    """
    payload = {"sub": str(user.id), "email": user.email}
    access = create_access_token(payload)
    refresh = create_refresh_token(payload)
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
    }


REFRESH_TOKEN_TTL_SECONDS: int = _REFRESH_TOKEN_EXPIRE_DAYS * 86_400
