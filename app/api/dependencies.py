
"""
Authentication dependencies for protected API endpoints.

Purpose:
Validate JWT bearer tokens and retrieve the authenticated user
from PostgreSQL.

Responsibilities:
- Extract bearer tokens from HTTP Authorization headers.
- Validate JWT signatures, expiration, and access-token type.
- Validate the token subject as a user UUID.
- Retrieve the corresponding user and eagerly load authorization data.
- Reject nonexistent or inactive users.
- Reject users belonging to inactive organizations.
- Enforce valid department assignments for department-level roles.

This module does not:
- Generate access tokens.
- Authenticate passwords.
- Register users.
- Validate ownership of individual Types, Documents, or Revisions.
  Those checks belong to the protected endpoint's authorization logic.
"""

from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User


# Extract JWT access tokens from HTTP Bearer Authorization headers.
bearer_scheme = HTTPBearer(
    auto_error=False,
)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Validate the bearer token and retrieve its authorized user.

    Args:
        credentials:
            Bearer credentials extracted from the Authorization header.

        db:
            Asynchronous database session provided by FastAPI.

    Returns:
        The active User with authorization relationships loaded.

    Raises:
        HTTPException:
            401 when credentials are missing, invalid, or expired,
            or when the associated user does not exist or is inactive.

            403 when the user's organization is inactive, the role is
            unsupported, or a department-level role has no valid
            active department assignment.
    """

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    authorization_exception = HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Your account is not authorized to access this resource.",
    )

    if credentials is None:
        raise credentials_exception

    token = credentials.credentials

    # Validate the JWT signature, expiration, and token type.
    payload = decode_access_token(token)

    if payload is None:
        raise credentials_exception

    # Extract and validate the authenticated user's UUID.
    subject = payload.get("sub")

    try:
        user_id = UUID(subject)
    except (ValueError, TypeError, AttributeError):
        raise credentials_exception from None

    # Retrieve the user and eagerly load authorization relationships.
    # This prevents asynchronous lazy-loading errors when checking
    # role, organization, and department information.
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.role),
            selectinload(User.organization),
            selectinload(User.department),
        )
        .where(User.id == user_id)
    )

    user = result.scalar_one_or_none()

    # Reject missing and inactive accounts.
    if user is None or not user.is_active:
        raise credentials_exception

    # Reject accounts belonging to inactive organizations.
    if (
        user.organization is None
        or not user.organization.is_active
    ):
        raise authorization_exception

    # Only the three configured system roles are permitted.
    role_code = user.role.code if user.role is not None else None

    if role_code not in {
        "super_admin",
        "department_admin",
        "department_user",
    }:
        raise authorization_exception

    # Department-level roles must have an active department
    # belonging to their own organization.
    if role_code in {"department_admin", "department_user"}:
        if (
            user.department is None
            or not user.department.is_active
            or user.department.organization_id != user.organization_id
        ):
            raise authorization_exception

    return user
