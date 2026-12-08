
"""
Purpose:
Create one temporary development user for testing the authentication API.

This is an administrative development script, not a public registration
endpoint. It creates a user in the existing AHL Industrial Solution
organization, assigned to the Maintenance department and department_user
role.

The password is requested securely and stored only as a password hash.

Run from the project root:
    python .\scripts\create_test_user.py
"""

import asyncio
import getpass
import sys
from pathlib import Path
from uuid import UUID

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select

from app.core.security import hash_password
from app.database.session import AsyncSessionLocal
from app.models.department import Department
from app.models.organization import Organization
from app.models.role import Role
from app.models.user import User


# Existing development organization and department.
ORGANIZATION_ID = UUID(
    "c4042cc5-c7bb-4313-9b84-54c44d81cb63"
)

DEPARTMENT_ID = UUID(
    "ac9eef55-2a55-426d-b445-3e2b35ca5788"
)

ROLE_CODE = "department_user"


async def create_test_user() -> None:
    """Create one development user after validating its references."""

    print("Development test-user creation")
    print("--------------------------------")

    full_name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()

    if not full_name:
        print("Error: Full name cannot be empty.")
        return

    if not email or "@" not in email:
        print("Error: Enter a valid email address.")
        return

    password = getpass.getpass("Password: ")
    password_confirmation = getpass.getpass("Confirm password: ")

    if not password:
        print("Error: Password cannot be empty.")
        return

    if password != password_confirmation:
        print("Error: Passwords do not match.")
        return

    async with AsyncSessionLocal() as session:

        async with session.begin():

            organization = await session.get(
                Organization,
                ORGANIZATION_ID,
            )

            department = await session.get(
                Department,
                DEPARTMENT_ID,
            )

            role_result = await session.execute(
                select(Role).where(Role.code == ROLE_CODE)
            )
            role = role_result.scalar_one_or_none()

            if organization is None:
                print("Error: Development organization not found.")
                return

            if department is None:
                print("Error: Maintenance department not found.")
                return

            if department.organization_id != ORGANIZATION_ID:
                print(
                    "Error: Department does not belong to "
                    "the selected organization."
                )
                return

            if role is None:
                print(f"Error: Role '{ROLE_CODE}' not found.")
                return

            existing_user_result = await session.execute(
                select(User.id).where(
                    User.organization_id == ORGANIZATION_ID,
                    User.email == email,
                )
            )

            if existing_user_result.scalar_one_or_none() is not None:
                print(
                    "Error: A user with this email already exists "
                    "in the organization."
                )
                return

            user = User(
                organization_id=ORGANIZATION_ID,
                department_id=DEPARTMENT_ID,
                role_id=role.id,
                full_name=full_name,
                email=email,
                hashed_password=hash_password(password),
                is_active=True,
                is_verified=False,
            )

            session.add(user)
            await session.flush()

            created_user_id = user.id

    print("\nDevelopment test user created successfully.")
    print(f"User ID: {created_user_id}")
    print(f"Email: {email}")
    print(f"Role: {ROLE_CODE}")
    print("Account active: Yes")
    print("Account verified: No")


if __name__ == "__main__":
    asyncio.run(create_test_user())
