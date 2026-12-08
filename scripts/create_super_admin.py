
"""
Create the first Super Admin account.

Run from the project root:
    python ./scripts/create_super_admin.py

Uses the existing PostgreSQL session, SQLAlchemy models,
and Argon2 password-hashing implementation.
"""

import asyncio
import sys
from pathlib import Path
from getpass import getpass

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select

from app.database.session import AsyncSessionLocal, close_database_connection
from app.core.security import hash_password
from app.models.organization import Organization
from app.models.role import Role
from app.models.user import User


ORGANIZATION_CODE = "ORG-101"
SUPER_ADMIN_ROLE_CODE = "super_admin"


async def create_super_admin() -> None:
    """Create the first Super Admin account if one does not exist."""

    print("\nCreate Super Admin Account")
    print("-" * 35)

    full_name = input("Full name: ").strip()
    email = input("Email address: ").strip().lower()

    if not full_name:
        print("Error: Full name cannot be empty.")
        return

    if not email:
        print("Error: Email address cannot be empty.")
        return

    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")

    if not password:
        print("Error: Password cannot be empty.")
        return

    if password != confirm_password:
        print("Error: Passwords do not match.")
        return

    try:
        async with AsyncSessionLocal() as db:

            async with db.begin():

                # Find the existing organization.
                organization_result = await db.execute(
                    select(Organization).where(
                        Organization.code == ORGANIZATION_CODE
                    )
                )
                organization = organization_result.scalar_one_or_none()

                if organization is None:
                    raise ValueError(
                        f"Organization {ORGANIZATION_CODE} was not found."
                    )

                # Find the existing Super Admin role.
                role_result = await db.execute(
                    select(Role).where(
                        Role.code == SUPER_ADMIN_ROLE_CODE
                    )
                )
                role = role_result.scalar_one_or_none()

                if role is None:
                    raise ValueError(
                        "The super_admin role was not found. "
                        "Check the existing roles in the database."
                    )

                # Prevent accidental creation of another Super Admin.
                existing_admin_result = await db.execute(
                    select(User.id).where(
                        User.organization_id == organization.id,
                        User.role_id == role.id,
                    )
                )

                if existing_admin_result.scalar_one_or_none() is not None:
                    raise ValueError(
                        "A Super Admin account already exists "
                        "for this organization. No account was created."
                    )

                # Prevent duplicate email addresses within the organization.
                existing_email_result = await db.execute(
                    select(User.id).where(
                        User.organization_id == organization.id,
                        User.email == email,
                    )
                )

                if existing_email_result.scalar_one_or_none() is not None:
                    raise ValueError(
                        "This email address is already registered "
                        "in the organization."
                    )

                # Create the Super Admin account.
                user = User(
                    organization_id=organization.id,
                    department_id=None,
                    role_id=role.id,
                    full_name=full_name,
                    email=email,
                    hashed_password=hash_password(password),
                    is_active=True,
                    is_verified=True,
                )

                db.add(user)
                await db.flush()
                await db.refresh(user)

                generated_user_code = user.code

        print("\nSuper Admin account created successfully.")
        print("\nAccount Details")
        print("-" * 35)
        print(f"User Code:    {generated_user_code}")
        print(f"Full Name:    {full_name}")
        print(f"Email:        {email}")
        print(f"Organization: {ORGANIZATION_CODE}")
        print(f"Role:         {SUPER_ADMIN_ROLE_CODE}")
        print("Department:   None")
        print("Active:       True")
        print("Verified:     True")
        print("\nKeep your password secure.")

    finally:
        await close_database_connection()


if __name__ == "__main__":
    try:
        asyncio.run(create_super_admin())
    except ValueError as error:
        print(f"\nSetup stopped: {error}")
    except Exception as error:
        print(f"\nAn unexpected error occurred: {error}")
        raise
