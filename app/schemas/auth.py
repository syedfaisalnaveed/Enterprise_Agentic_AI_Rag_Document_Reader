
"""
Authentication API schemas.

Purpose:
Define request and response structures for user authentication.

Schemas:
- LoginRequest: validates organization, department, user code,
  and password submitted during login.
- TokenResponse: defines the access-token response.

These schemas handle API data validation and serialization.
Authentication logic belongs to app.services.auth_service.
"""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class LoginRequest(BaseModel):
    """
    Validate the credentials submitted during login.

    Users identify themselves using:
    - Organization ID: selected internally through the organization dropdown.
    - Department ID: selected internally through the department dropdown.
    - User Code: human-readable identifier such as USR-101.
    - Password: user's account password.

    Department ID is optional to accommodate super_admin accounts
    that are not assigned to a specific department.

    Actual organization, department, role, and account validation
    belongs to the authentication service.
    """

    model_config = ConfigDict(extra="forbid")

    organization_id: UUID

    department_id: UUID | None = None

    user_code: str = Field(
        min_length=7,
        max_length=20,
        pattern=r"^USR-\d+$",
        examples=["USR-101"],
    )

    password: SecretStr


class TokenResponse(BaseModel):
    """
    Represent a successfully issued JWT access token.
    """

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
