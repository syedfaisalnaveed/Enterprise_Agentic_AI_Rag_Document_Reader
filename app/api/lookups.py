
"""
Lookup API routes.

Purpose:
Provide reference data required by the frontend dropdowns
and support authorized Type management.

Endpoints:
- GET /lookups/organizations:
  Return active organizations.
- GET /lookups/departments:
  Return active departments belonging to a selected organization.
- GET /lookups/types:
  Return Types belonging to an authorized department.
- POST /lookups/types:
  Create a Type within an authorized department.
- PATCH /lookups/types/{type_id}:
  Update a Type's name, description, or active status.

Security:
- Organization and department lookups provide public reference data.
- Type lookup and management require JWT authentication.
- Super Admin can manage Types across their organization.
- Department Admin can manage Types only in their assigned department.
- Department User can only retrieve active Types in their assigned department.
- Organization ownership is always derived from the authenticated user.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.department import Department
from app.models.organization import Organization
from app.models.type import Type
from app.models.user import User
from app.schemas.department import DepartmentResponse
from app.schemas.organization import OrganizationResponse
from app.schemas.type import TypeCreate, TypeResponse, TypeUpdate


router = APIRouter(
    prefix="/lookups",
    tags=["Frontend Lookups"],
)


@router.get(
    "/organizations",
    response_model=list[OrganizationResponse],
    summary="Get active organizations",
)
async def get_organizations(
    db: AsyncSession = Depends(get_db),
) -> list[OrganizationResponse]:
    """Return all active organizations."""

    statement = (
        select(Organization)
        .where(Organization.is_active.is_(True))
        .order_by(Organization.code)
    )

    result = await db.execute(statement)

    return list(result.scalars().all())


@router.get(
    "/departments",
    response_model=list[DepartmentResponse],
    summary="Get active departments for an organization",
)
async def get_departments(
    organization_id: UUID = Query(
        ...,
        description="UUID of the selected organization",
    ),
    db: AsyncSession = Depends(get_db),
) -> list[DepartmentResponse]:
    """Return active departments belonging to the selected organization."""

    statement = (
        select(Department)
        .where(
            Department.organization_id == organization_id,
            Department.is_active.is_(True),
        )
        .order_by(Department.code)
    )

    result = await db.execute(statement)

    return list(result.scalars().all())


@router.get(
    "/types",
    response_model=list[TypeResponse],
    summary="Get authorized Types for a department",
)
async def get_types(
    department_id: UUID = Query(
        ...,
        description="UUID of the selected department",
    ),
    include_inactive: bool = Query(
        False,
        description="Include inactive Types for administrator management.",
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[TypeResponse]:
    """
    Return Types belonging to an authorized department.

    Super Admin can select any department in their organization.
    Department Admin can access only their assigned department.
    Department User can retrieve only active Types in their department.
    """

    organization_id = current_user.organization_id
    role_code = current_user.role.code

    if role_code == "super_admin":
        effective_department_id = department_id

    elif role_code == "department_admin":
        effective_department_id = current_user.department_id

        if (
            effective_department_id is None
            or department_id != effective_department_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access this department.",
            )

    elif role_code == "department_user":
        effective_department_id = current_user.department_id

        if (
            effective_department_id is None
            or department_id != effective_department_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access this department.",
            )

        if include_inactive:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot retrieve inactive Types.",
            )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access Type information.",
        )

    department_statement = select(Department.id).where(
        Department.id == effective_department_id,
        Department.organization_id == organization_id,
        Department.is_active.is_(True),
    )

    department_result = await db.execute(department_statement)

    if department_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested resource was not found or is not accessible.",
        )

    type_statement = select(Type).where(
        Type.department_id == effective_department_id,
    )

    if not include_inactive:
        type_statement = type_statement.where(
            Type.is_active.is_(True),
        )

    type_statement = type_statement.order_by(Type.code)

    type_result = await db.execute(type_statement)

    return list(type_result.scalars().all())


@router.post(
    "/types",
    response_model=TypeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Type in an authorized department",
)
async def create_type(
    type_data: TypeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TypeResponse:
    """
    Create a Type within an authorized department.

    Authorization:
    - Super Admin can create Types in any active department
      belonging to their organization.
    - Department Admin can create Types only in their assigned
      department.
    - Department User cannot create Types.
    """

    organization_id = current_user.organization_id
    role_code = current_user.role.code
    requested_department_id = type_data.department_id

    if role_code == "super_admin":
        effective_department_id = requested_department_id

    elif role_code == "department_admin":
        effective_department_id = current_user.department_id

        if (
            effective_department_id is None
            or requested_department_id != effective_department_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can create Types only in your assigned department.",
            )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to create Types.",
        )

    department_statement = select(Department.id).where(
        Department.id == effective_department_id,
        Department.organization_id == organization_id,
        Department.is_active.is_(True),
    )

    department_result = await db.execute(department_statement)

    if department_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested department was not found or is not accessible.",
        )

    duplicate_statement = select(Type.id).where(
        Type.department_id == effective_department_id,
        Type.name == type_data.name,
    )

    duplicate_result = await db.execute(duplicate_statement)

    if duplicate_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Type with this name already exists in this department.",
        )

    new_type = Type(
        department_id=effective_department_id,
        name=type_data.name,
        description=type_data.description,
    )

    db.add(new_type)

    try:
        await db.commit()
        await db.refresh(new_type)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The Type could not be created because a conflicting record already exists.",
        )

    return new_type


@router.patch(
    "/types/{type_id}",
    response_model=TypeResponse,
    summary="Update an existing Type",
)
async def update_type(
    type_id: UUID,
    type_data: TypeUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TypeResponse:
    """
    Update an existing Type.

    Supported changes:
    - Rename the Type.
    - Update or clear its description.
    - Activate or deactivate the Type.

    Authorization:
    - Super Admin can update Types across their organization.
    - Department Admin can update Types only in their department.
    - Department User cannot update Types.
    """

    role_code = current_user.role.code

    if role_code not in {"super_admin", "department_admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify Types.",
        )

    # Retrieve the Type together with its owning department.
    statement = (
        select(Type)
        .join(
            Department,
            Type.department_id == Department.id,
        )
        .where(
            Type.id == type_id,
            Department.organization_id == current_user.organization_id,
            Department.is_active.is_(True),
        )
    )

    result = await db.execute(statement)
    existing_type = result.scalar_one_or_none()

    if existing_type is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested Type was not found or is not accessible.",
        )

    # Department Admin is restricted to their assigned department.
    if (
        role_code == "department_admin"
        and existing_type.department_id != current_user.department_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can modify Types only in your assigned department.",
        )

    update_fields = type_data.model_dump(exclude_unset=True)

    # Check whether the new name already exists in this department.
    if "name" in update_fields:
        duplicate_statement = select(Type.id).where(
            Type.department_id == existing_type.department_id,
            Type.name == update_fields["name"],
            Type.id != existing_type.id,
        )

        duplicate_result = await db.execute(duplicate_statement)

        if duplicate_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A Type with this name already exists in this department.",
            )

    for field, value in update_fields.items():
        setattr(existing_type, field, value)

    try:
        await db.commit()
        await db.refresh(existing_type)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The Type could not be updated because a conflicting record already exists.",
        )

    return existing_type
