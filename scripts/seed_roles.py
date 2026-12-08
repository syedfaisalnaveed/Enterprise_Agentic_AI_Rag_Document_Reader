
"""
Purpose:
Initialize the three approved system roles in PostgreSQL.

This script is safe to execute multiple times because it
checks existing role codes before inserting new records.

add 3 roles by calling

python .\scripts\seed_roles.py
Output:
Role initialization completed.
New roles inserted: 3

"""

import asyncio
import sys
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select

from app.database.session import AsyncSessionLocal
from app.models.role import Role


# The three approved system roles.
ROLE_DEFINITIONS = [
    {
        "code": "super_admin",
        "name": "Super Admin",
        "description": (
            "Organization-wide administration and configuration."
        ),
    },
    {
        "code": "department_admin",
        "name": "Department Admin",
        "description": (
            "Administration of the assigned department."
        ),
    },
    {
        "code": "department_user",
        "name": "Department User",
        "description": (
            "Troubleshooting access within the assigned department."
        ),
    },
]


async def seed_roles() -> None:
    """Insert approved system roles that do not already exist."""

    role_codes = [
        role["code"] for role in ROLE_DEFINITIONS
    ]

    async with AsyncSessionLocal() as session:

        async with session.begin():

            result = await session.execute(
                select(Role.code).where(
                    Role.code.in_(role_codes)
                )
            )

            existing_codes = set(result.scalars().all())

            inserted_count = 0

            for role_data in ROLE_DEFINITIONS:

                if role_data["code"] in existing_codes:
                    print(
                        f"Already exists: {role_data['code']}"
                    )
                    continue

                session.add(
                    Role(
                        **role_data,
                        is_system_role=True,
                    )
                )

                print(
                    f"Adding role: {role_data['code']}"
                )

                inserted_count += 1

    print("\nRole initialization completed.")
    print(f"New roles inserted: {inserted_count}")


if __name__ == "__main__":
    asyncio.run(seed_roles())


"""
AFter running verify records

> psql -U enterprise_ai_app -d enterprise_ai -c "SELECT code, name, is_system_role FROM roles ORDER BY code;"

Output:

       code       |       name       | is_system_role                                                                                                         
------------------+------------------+----------------
 department_admin | Department Admin | t
 department_user  | Department User  | t
 super_admin      | Super Admin      | t
(3 rows)



"""