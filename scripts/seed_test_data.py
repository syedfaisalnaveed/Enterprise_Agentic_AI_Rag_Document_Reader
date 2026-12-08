
"""
Purpose:
Create the initial organizational records required for testing
document registration and document processing.

Records:
- Organization: AHL Industrial Solution
- Department: Maintenance
- Type: Furnace

The script is safe to run repeatedly. Existing records are reused.
PostgreSQL generates the human-readable business codes.
"""

import asyncio

from sqlalchemy import select

from app.database.session import (
    AsyncSessionLocal,
    close_database_connection,
)
from app.models import Organization, Department, Type


async def seed_initial_data():
    """Create or retrieve the initial organizational records."""

    async with AsyncSessionLocal() as session:
        try:
            # -------------------------------------------------
            # 1. ORGANIZATION
            # -------------------------------------------------

            organization = await session.scalar(
                select(Organization).where(
                    Organization.name == "AHL Industrial Solution"
                )
            )

            if organization is None:
                organization = Organization(
                    name="AHL Industrial Solution"
                )
                session.add(organization)
                await session.flush()
                print("Created Organization.")
            else:
                print("Organization already exists.")

            if not organization.is_active:
                raise ValueError("The Organization is inactive.")

            # -------------------------------------------------
            # 2. DEPARTMENT
            # -------------------------------------------------

            department = await session.scalar(
                select(Department).where(
                    Department.organization_id == organization.id,
                    Department.name == "Maintenance",
                )
            )

            if department is None:
                department = Department(
                    organization_id=organization.id,
                    name="Maintenance",
                    description="Industrial equipment maintenance.",
                )
                session.add(department)
                await session.flush()
                print("Created Department.")
            else:
                print("Department already exists.")

            if not department.is_active:
                raise ValueError("The Department is inactive.")

            # -------------------------------------------------
            # 3. TYPE
            # -------------------------------------------------

            document_type = await session.scalar(
                select(Type).where(
                    Type.department_id == department.id,
                    Type.name == "Furnace",
                )
            )

            if document_type is None:
                document_type = Type(
                    department_id=department.id,
                    name="Furnace",
                    description="Furnace manuals and technical documents.",
                )
                session.add(document_type)
                await session.flush()
                print("Created Type.")
            else:
                print("Type already exists.")

            if not document_type.is_active:
                raise ValueError("The Type is inactive.")

            await session.commit()

            # Retrieve database-generated values.
            await session.refresh(organization)
            await session.refresh(department)
            await session.refresh(document_type)

            print("\n========== INITIAL DATA ==========")

            print(
                f"Organization: {organization.code} | "
                f"{organization.name}"
            )
            print(f"Organization UUID: {organization.id}")

            print(
                f"\nDepartment: {department.code} | "
                f"{department.name}"
            )
            print(f"Department UUID: {department.id}")

            print(
                f"\nType: {document_type.code} | "
                f"{document_type.name}"
            )
            print(f"Type UUID: {document_type.id}")

            print("\nInitial database records are ready.")

        except Exception:
            await session.rollback()
            raise


async def main():
    try:
        await seed_initial_data()
    finally:
        await close_database_connection()


if __name__ == "__main__":
    asyncio.run(main())



"""
RUN CODE
---------
> python -m scripts.seed_test_data

OUTPUT:
-------
2026-12-02 15:28:23,764 INFO sqlalchemy.engine.Engine select pg_catalog.version()
2026-12-02 15:28:23,764 INFO sqlalchemy.engine.Engine [raw sql] ()
2026-12-02 15:28:23,766 INFO sqlalchemy.engine.Engine select current_schema()
2026-12-02 15:28:23,766 INFO sqlalchemy.engine.Engine [raw sql] ()
2026-12-02 15:28:23,767 INFO sqlalchemy.engine.Engine show standard_conforming_strings
2026-12-02 15:28:23,767 INFO sqlalchemy.engine.Engine [raw sql] ()
2026-12-02 15:28:23,768 INFO sqlalchemy.engine.Engine BEGIN (implicit)
2026-12-02 15:28:23,778 INFO sqlalchemy.engine.Engine SELECT organizations.id, organizations.code, organizations.name, organizations.is_active, organizations.created_at 
FROM organizations 
WHERE organizations.name = $1::VARCHAR
2026-12-02 15:28:23,778 INFO sqlalchemy.engine.Engine [generated in 0.00029s] ('AHL Industrial Solution',)
2026-12-02 15:28:23,785 INFO sqlalchemy.engine.Engine INSERT INTO organizations (id, name, is_active) VALUES ($1::UUID, $2::VARCHAR, $3::BOOLEAN) RETURNING organizations.code, organizations.created_at
2026-12-02 15:28:23,786 INFO sqlalchemy.engine.Engine [generated in 0.00084s] (UUID('c4042cc5-c7bb-4313-9b84-54c44d81cb63'), 'AHL Industrial Solution', True)
Created Organization.
2026-12-02 15:28:23,807 INFO sqlalchemy.engine.Engine SELECT departments.id, departments.code, departments.organization_id, departments.name, departments.description, departments.is_active, departments.created_at 
FROM departments 
WHERE departments.organization_id = $1::UUID AND departments.name = $2::VARCHAR
2026-12-02 15:28:23,807 INFO sqlalchemy.engine.Engine [generated in 0.00023s] (UUID('c4042cc5-c7bb-4313-9b84-54c44d81cb63'), 'Maintenance')
2026-12-02 15:28:23,812 INFO sqlalchemy.engine.Engine INSERT INTO departments (id, organization_id, name, description, is_active) VALUES ($1::UUID, $2::UUID, $3::VARCHAR, $4::VARCHAR, $5::BOOLEAN) RETURNING departments.code, departments.created_at
2026-12-02 15:28:23,812 INFO sqlalchemy.engine.Engine [generated in 0.00026s] (UUID('ac9eef55-2a55-426d-b445-3e2b35ca5788'), UUID('c4042cc5-c7bb-4313-9b84-54c44d81cb63'), 'Maintenance', 'Industrial equipment maintenance.', True)
Created Department.
2026-12-02 15:28:23,818 INFO sqlalchemy.engine.Engine SELECT types.id, types.code, types.department_id, types.name, types.description, types.is_active, types.created_at 
FROM types 
WHERE types.department_id = $1::UUID AND types.name = $2::VARCHAR
2026-12-02 15:28:23,818 INFO sqlalchemy.engine.Engine [generated in 0.00020s] (UUID('ac9eef55-2a55-426d-b445-3e2b35ca5788'), 'Furnace')
2026-12-02 15:28:23,824 INFO sqlalchemy.engine.Engine INSERT INTO types (id, department_id, name, description, is_active) VALUES ($1::UUID, $2::UUID, $3::VARCHAR, $4::VARCHAR, $5::BOOLEAN) RETURNING types.code, types.created_at
2026-12-02 15:28:23,824 INFO sqlalchemy.engine.Engine [generated in 0.00027s] (UUID('67d6cd0c-1c5a-4570-a14e-979c754eecf6'), UUID('ac9eef55-2a55-426d-b445-3e2b35ca5788'), 'Furnace', 'Furnace manuals and technical documents.', True)
Created Type.
2026-12-02 15:28:23,827 INFO sqlalchemy.engine.Engine COMMIT
2026-12-02 15:28:23,830 INFO sqlalchemy.engine.Engine BEGIN (implicit)
2026-12-02 15:28:23,831 INFO sqlalchemy.engine.Engine SELECT organizations.id, organizations.code, organizations.name, organizations.is_active, organizations.created_at 
FROM organizations 
WHERE organizations.id = $1::UUID
2026-12-02 15:28:23,831 INFO sqlalchemy.engine.Engine [generated in 0.00022s] (UUID('c4042cc5-c7bb-4313-9b84-54c44d81cb63'),)
2026-12-02 15:28:23,834 INFO sqlalchemy.engine.Engine SELECT departments.id, departments.code, departments.organization_id, departments.name, departments.description, departments.is_active, departments.created_at 
FROM departments 
WHERE departments.id = $1::UUID
2026-12-02 15:28:23,834 INFO sqlalchemy.engine.Engine [generated in 0.00020s] (UUID('ac9eef55-2a55-426d-b445-3e2b35ca5788'),)
2026-12-02 15:28:23,836 INFO sqlalchemy.engine.Engine SELECT types.id, types.code, types.department_id, types.name, types.description, types.is_active, types.created_at 
FROM types 
WHERE types.id = $1::UUID
2026-12-02 15:28:23,836 INFO sqlalchemy.engine.Engine [generated in 0.00017s] (UUID('67d6cd0c-1c5a-4570-a14e-979c754eecf6'),)

========== INITIAL DATA ==========
Organization: ORG-101 | AHL Industrial Solution
Organization UUID: c4042cc5-c7bb-4313-9b84-54c44d81cb63

Department: DEP-101 | Maintenance
Department UUID: ac9eef55-2a55-426d-b445-3e2b35ca5788

Type: TYP-101 | Furnace
Type UUID: 67d6cd0c-1c5a-4570-a14e-979c754eecf6

Initial database records are ready.
2026-12-02 15:28:23,838 INFO sqlalchemy.engine.Engine ROLLBACK


"""