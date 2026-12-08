
"""
Authentication service.

Purpose:
Authenticate platform users against their stored PostgreSQL records.

Responsibilities:
- Retrieve users using organization ID and human-readable user code.
- Verify submitted passwords against stored password hashes.
- Reject invalid credentials and inactive accounts.
- Validate the selected organization and department.
- Enforce department assignment according to the user's role.
- Return the authenticated user when verification succeeds.

This module does not:
- Create or update user accounts.
- Generate or decode JWT tokens.
- Enforce API endpoint permissions.
- Manage database session creation or disposal.

Password and JWT operations belong to app.core.security.
Database session management belongs to app.database.session.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.models.department import Department
from app.models.organization import Organization
from app.models.role import Role
from app.models.user import User


async def authenticate_user(
    db: AsyncSession,
    organization_id: UUID,
    department_id: UUID | None,
    user_code: str,
    password: str,
) -> User | None:
    """
    Authenticate a user within a specific organization.

    Args:
        db:
            Active asynchronous SQLAlchemy database session.

        organization_id:
            UUID of the organization selected during login.

        department_id:
            UUID of the selected department.
            Optional for super_admin accounts.

        user_code:
            Human-readable user identifier, such as USR-101.

        password:
            Plain-text password submitted during login.

    Returns:
        The authenticated User object when all checks succeed.
        None when credentials, account status, organization,
        department, or role validation fails.
    """

    # Retrieve the user, role code, and organization status.
    statement = (
        select(User, Role.code, Organization.is_active)
        .join(Role, User.role_id == Role.id)
        .join(Organization, User.organization_id == Organization.id)
        .where(
            User.organization_id == organization_id,
            User.code == user_code.strip().upper(),
        )
    )

    result = await db.execute(statement)
    record = result.one_or_none()

    if record is None:
        return None

    user, role_code, organization_is_active = record

    # Reject inactive users and organizations.
    if not user.is_active or not organization_is_active:
        return None

    # Verify the submitted password against the stored hash.
    if not verify_password(
        password,
        user.hashed_password,
    ):
        return None

    # Only the three approved application roles are accepted.
    if role_code not in {
        "super_admin",
        "department_admin",
        "department_user",
    }:
        return None

    # Department-bound users must select their assigned department.
    if role_code in {
        "department_admin",
        "department_user",
    }:
        if user.department_id is None:
            return None

        if department_id != user.department_id:
            return None

    # A super_admin can log in without selecting a department.
    # If a department is selected, it must belong to the
    # selected organization and must be active.
    if department_id is not None:
        department_statement = select(Department.id).where(
            Department.id == department_id,
            Department.organization_id == organization_id,
            Department.is_active.is_(True),
        )

        department_result = await db.execute(department_statement)

        if department_result.scalar_one_or_none() is None:
            return None

    return user
