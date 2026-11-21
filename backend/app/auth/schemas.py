"""
Pydantic v2 schemas for the auth module.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# User schemas
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    """Schema for registering a new user."""

    model_config = ConfigDict(from_attributes=True)

    email: EmailStr = Field(..., description="Valid email address")
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="3–50 alphanumeric characters, underscores, or hyphens",
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Password (8–128 characters)",
    )

    @field_validator("password")
    @classmethod
    def password_complexity(cls, value: str) -> str:
        errors: list[str] = []
        if not any(c.isupper() for c in value):
            errors.append("at least one uppercase letter")
        if not any(c.islower() for c in value):
            errors.append("at least one lowercase letter")
        if not any(c.isdigit() for c in value):
            errors.append("at least one digit")
        if not any(c in r"""!@#$%^&*()_+-=[]{}|;':",.<>?/`~\\""" for c in value):
            errors.append("at least one special character")
        if errors:
            raise ValueError("Password must contain " + ", ".join(errors))
        return value


class UserLogin(BaseModel):
    """Schema for email/password login (used by the JSON login endpoint)."""

    model_config = ConfigDict(from_attributes=True)

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Public representation of a user returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    username: str
    is_active: bool
    is_superuser: bool
    created_at: datetime


class UserUpdate(BaseModel):
    """Fields that a user may update on their own profile."""

    model_config = ConfigDict(from_attributes=True)

    email: Optional[EmailStr] = None
    username: Optional[str] = Field(
        default=None,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )


# ---------------------------------------------------------------------------
# Token schemas
# ---------------------------------------------------------------------------


class Token(BaseModel):
    """Access + refresh token pair returned after successful authentication."""

    model_config = ConfigDict(from_attributes=True)

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Payload extracted from a decoded JWT."""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: EmailStr


class RefreshTokenRequest(BaseModel):
    """Body expected by POST /auth/refresh."""

    model_config = ConfigDict(from_attributes=True)

    refresh_token: str


class MessageResponse(BaseModel):
    """Generic message envelope."""

    model_config = ConfigDict(from_attributes=True)

    message: str
