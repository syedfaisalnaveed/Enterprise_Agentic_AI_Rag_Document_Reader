"""
Pydantic schemas for user-management API requests and responses.

These schemas validate incoming data and define the user data returned
by the API. Authorization rules (organization, department, and role scope)
must still be enforced by the API layer.
"""

from datetime import datetime
import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UserCreate(BaseModel):
    """Validate data required to create a user."""

    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    department_id: uuid.UUID | None = None
    role_name: str = Field(min_length=1, max_length=50)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("role_name")
    @classmethod
    def normalize_role_name(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in {"department_admin", "department_user"}:
            raise ValueError("Role must be department_admin or department_user.")
        return value


class UserUpdate(BaseModel):
    """Validate editable user profile fields."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: str | None = Field(default=None, min_length=5, max_length=255)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if self.full_name is None and self.email is None:
            raise ValueError("Provide at least one field to update.")
        return self


class UserPasswordReset(BaseModel):
    """Validate a new password for an existing user."""

    new_password: str = Field(min_length=8, max_length=128)


class UserStatusUpdate(BaseModel):
    """Validate an account activation/deactivation request."""

    is_active: bool


class UserResponse(BaseModel):
    """Define the user information returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    organization_id: uuid.UUID
    department_id: uuid.UUID | None
    role_id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    is_verified: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime
