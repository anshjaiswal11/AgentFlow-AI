"""
Auth router — /auth endpoints for AgentFlow AI.

Endpoints
---------
POST   /auth/register   Register a new user; returns Token pair.
POST   /auth/login      OAuth2 password-flow login; returns Token pair.
GET    /auth/me         Return the authenticated user's profile.
PUT    /auth/me         Update the authenticated user's profile.
POST   /auth/logout     Blacklist the current access token in Redis.
POST   /auth/refresh    Exchange a valid refresh token for a new Token pair.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service as auth_service
from app.auth.dependencies import get_current_active_user, get_current_user
from app.auth.models import User
from app.auth.schemas import (
    MessageResponse,
    RefreshTokenRequest,
    Token,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.database import get_db
from app.redis_client import get_redis

router = APIRouter(tags=["Authentication"])

# Redis key helpers
_BLACKLIST_PREFIX = "token_blacklist:"
_REFRESH_PREFIX = "refresh_token:"


# ---------------------------------------------------------------------------
# POST /auth/register
# ---------------------------------------------------------------------------


@router.post(
    "/register",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    user_in: UserCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Token:
    """
    Create a new user account and return an access + refresh token pair.

    - Validates email uniqueness and password complexity.
    - Stores the refresh token in Redis with a 7-day TTL.
    """
    try:
        user = await auth_service.create_user(db, user_in)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    # Re-fetch the ORM object to build tokens (service returns a schema)
    db_user = await auth_service.get_user_by_email(db, user.email)
    pair = auth_service.build_token_pair(db_user)  # type: ignore[arg-type]

    # Persist refresh token in Redis
    await redis.setex(
        f"{_REFRESH_PREFIX}{db_user.id}",
        auth_service.REFRESH_TOKEN_TTL_SECONDS,
        pair["refresh_token"],
    )

    return Token(**pair)


# ---------------------------------------------------------------------------
# POST /auth/login
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=Token,
    summary="Authenticate with email + password (OAuth2 form)",
)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Token:
    """
    Authenticate using the standard OAuth2 password flow.

    ``username`` field is treated as the user's **email** to remain
    compatible with the OAuth2PasswordRequestForm contract while keeping
    email-based auth.
    """
    user = await auth_service.authenticate_user(db, form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is deactivated",
        )

    pair = auth_service.build_token_pair(user)

    # Overwrite any existing refresh token for this user
    await redis.setex(
        f"{_REFRESH_PREFIX}{user.id}",
        auth_service.REFRESH_TOKEN_TTL_SECONDS,
        pair["refresh_token"],
    )

    return Token(**pair)


# ---------------------------------------------------------------------------
# GET /auth/me
# ---------------------------------------------------------------------------


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Retrieve the current user's profile",
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> UserResponse:
    """Return the profile of the authenticated, active user."""
    return UserResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# PUT /auth/me
# ---------------------------------------------------------------------------


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update the current user's profile",
)
async def update_me(
    update_data: UserUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    """
    Update ``email`` and/or ``username``.

    Only the fields provided (non-None) are changed.
    Raises 409 on duplicate email or username.
    """
    if update_data.email and update_data.email != current_user.email:
        if await auth_service.get_user_by_email(db, update_data.email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already in use by another account",
            )
        current_user.email = update_data.email

    if update_data.username and update_data.username != current_user.username:
        if await auth_service.get_user_by_username(db, update_data.username):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username is already taken",
            )
        current_user.username = update_data.username

    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)
    return UserResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# POST /auth/logout
# ---------------------------------------------------------------------------


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout — blacklist the current access token",
)
async def logout(
    current_user: Annotated[User, Depends(get_current_user)],
    # We need the raw token string, so we re-declare the dependency inline.
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
    # Pull the raw Bearer token via the scheme so we can blacklist it.
    token: Annotated[
        str,
        Depends(
            # Import lazily to avoid circular dependency; the scheme is already
            # imported inside dependencies.py — reuse it here.
            __import__(
                "app.auth.dependencies",
                fromlist=["oauth2_scheme"],
            ).oauth2_scheme
        ),
    ],
) -> MessageResponse:
    """
    Add the access token to a Redis blacklist so it cannot be reused.

    The entry TTL is set to 31 minutes (slightly beyond the token's own 30-minute
    expiry) to cover any clock skew.
    """
    blacklist_ttl = 31 * 60  # seconds
    await redis.setex(f"{_BLACKLIST_PREFIX}{token}", blacklist_ttl, "1")

    # Remove the stored refresh token for this user
    await redis.delete(f"{_REFRESH_PREFIX}{current_user.id}")

    return MessageResponse(message="Successfully logged out")


# ---------------------------------------------------------------------------
# POST /auth/refresh
# ---------------------------------------------------------------------------


@router.post(
    "/refresh",
    response_model=Token,
    summary="Refresh — exchange a refresh token for a new token pair",
)
async def refresh_token(
    body: RefreshTokenRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Token:
    """
    Validate a refresh token and issue a fresh access + refresh token pair.

    - Verifies JWT signature and ``"type": "refresh"`` claim.
    - Checks that the token matches the one stored in Redis (single-use rotation).
    - On success, the old refresh token is replaced in Redis.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        token_data = auth_service.verify_token(body.refresh_token, expected_type="refresh")
    except JWTError:
        raise credentials_exception

    # Verify the token matches what we issued (token rotation guard)
    stored: bytes | None = await redis.get(f"{_REFRESH_PREFIX}{token_data.user_id}")
    if stored is None or stored.decode() != body.refresh_token:
        raise credentials_exception

    user = await auth_service.get_user_by_id(db, token_data.user_id)
    if user is None or not user.is_active:
        raise credentials_exception

    pair = auth_service.build_token_pair(user)

    # Rotate: overwrite with the new refresh token
    await redis.setex(
        f"{_REFRESH_PREFIX}{user.id}",
        auth_service.REFRESH_TOKEN_TTL_SECONDS,
        pair["refresh_token"],
    )

    return Token(**pair)
