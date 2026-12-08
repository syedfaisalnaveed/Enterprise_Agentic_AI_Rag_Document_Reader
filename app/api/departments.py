
"""
Department Management API.

Purpose:
Provide organization-scoped Department Management for Super Admin.

Endpoints:
- GET /departments:
  Retrieve departments belonging to the authenticated Super Admin's
  organization.
- POST /departments:
  Create a department within the authenticated Super Admin's
  organization.
- PATCH /departments/{department_id}:
  Update a department's name, description, or active status.

Security:
- Only Super Admin can access these endpoints.
- Organization ownership is always derived from the authenticated user.
- Department Admin and Department User cannot manage departments.
- Department codes are generated automatically by PostgreSQL.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.department import Department
from app.models.user import User
from app.schemas.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)


router = APIRouter(
    prefix="/departments",
    tags=["Department Management"],
)


def require_super_admin(current_user: User) -> None:
    """Restrict Department Management to Super Admin."""

    role_code = (
        current_user.role.code
        if current_user.role is not None
        else None
    )

    if role_code != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can manage departments.",
        )


@router.get(
    "",
    response_model=list[DepartmentResponse],
    summary="List organization departments",
)
async def list_departments(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DepartmentResponse]:
    """Return departments belonging to the authenticated organization."""

    require_super_admin(current_user)

    statement = (
        select(Department)
        .where(
            Department.organization_id == current_user.organization_id
        )
        .order_by(Department.code)
    )

    result = await db.execute(statement)

    return list(result.scalars().all())


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a department",
)
async def create_department(
    department_data: DepartmentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """Create a department inside the authenticated organization."""

    require_super_admin(current_user)

    # Never trust an organization ID supplied by the frontend.
    if department_data.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can create departments only in your organization.",
        )

    # Check for an existing department with the same name.
    duplicate_statement = select(Department.id).where(
        Department.organization_id == current_user.organization_id,
        Department.name == department_data.name,
    )

    duplicate_result = await db.execute(duplicate_statement)

    if duplicate_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists.",
        )

    new_department = Department(
        organization_id=current_user.organization_id,
        name=department_data.name,
        description=department_data.description,
    )

    db.add(new_department)

    try:
        await db.commit()
        await db.refresh(new_department)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The department could not be created because a conflicting record exists.",
        )

    return new_department


@router.patch(
    "/{department_id}",
    response_model=DepartmentResponse,
    summary="Update a department",
)
async def update_department(
    department_id: UUID,
    department_data: DepartmentUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DepartmentResponse:
    """
    Update a department's name, description, or active status.

    The department must belong to the authenticated organization.
    """

    require_super_admin(current_user)

    statement = select(Department).where(
        Department.id == department_id,
        Department.organization_id == current_user.organization_id,
    )

    result = await db.execute(statement)
    department = result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found in your organization.",
        )

    update_fields = department_data.model_dump(
        exclude_unset=True
    )

    # Check whether the requested name already exists.
    if "name" in update_fields:
        duplicate_statement = select(Department.id).where(
            Department.organization_id == current_user.organization_id,
            Department.name == update_fields["name"],
            Department.id != department.id,
        )

        duplicate_result = await db.execute(duplicate_statement)

        if duplicate_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A department with this name already exists.",
            )

    for field, value in update_fields.items():
        setattr(department, field, value)

    try:
        await db.commit()
        await db.refresh(department)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The department could not be updated because a conflicting record exists.",
        )

    return department
