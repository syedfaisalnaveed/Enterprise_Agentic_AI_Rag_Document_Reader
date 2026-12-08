"""
User Management API routes.

Purpose:
Provide authorized user-management operations for Super Admins
and Department Admins.

Endpoints:
- GET /users: List users within the requester's authorized scope.
- POST /users: Create an authorized department-level user.
- PATCH /users/{user_id}: Update a user's name or email.
- PATCH /users/{user_id}/password: Reset a user's password.
- PATCH /users/{user_id}/status: Activate or deactivate a user.

Security:
- Organization ownership is always derived from the authenticated user.
- Department Admins are restricted to their assigned department and
  can manage Department User accounts only.
- Super Admins can manage Department Admin and Department User
  accounts across their organization.
- Super Admin accounts cannot be created or managed through these routes.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.security import hash_password
from app.database.session import get_db
from app.models.department import Department
from app.models.role import Role
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserPasswordReset,
    UserResponse,
    UserStatusUpdate,
    UserUpdate,
)


router = APIRouter(
    prefix="/users",
    tags=["User Management"],
)


MANAGEABLE_ROLE_CODES = {
    "department_admin",
    "department_user",
}


def _raise_not_authorized() -> None:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to manage this user.",
    )


async def _get_managed_user(
    user_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> User:
    """
    Retrieve a user only when the target is inside the requester's scope.

    Super Admins can manage Department Admin and Department User accounts
    throughout their organization. Department Admins can manage only
    Department User accounts in their own department.
    """

    role_code = current_user.role.code

    statement = (
        select(User)
        .join(Role, User.role_id == Role.id)
        .where(
            User.id == user_id,
            User.organization_id == current_user.organization_id,
            Role.code.in_(MANAGEABLE_ROLE_CODES),
        )
    )

    if role_code == "department_admin":
        statement = statement.where(
            User.department_id == current_user.department_id,
            Role.code == "department_user",
        )
    elif role_code != "super_admin":
        _raise_not_authorized()

    result = await db.execute(statement)
    target_user = result.scalar_one_or_none()

    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested user was not found or is not accessible.",
        )

    return target_user


async def _get_active_department(
    department_id: UUID,
    organization_id: UUID,
    db: AsyncSession,
) -> Department:
    """Retrieve an active department belonging to the organization."""

    result = await db.execute(
        select(Department).where(
            Department.id == department_id,
            Department.organization_id == organization_id,
            Department.is_active.is_(True),
        )
    )
    department = result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested department was not found or is not accessible.",
        )

    return department


@router.get(
    "",
    response_model=list[UserResponse],
    summary="List users within the authenticated user's scope",
)
async def list_users(
    department_id: UUID | None = Query(
        default=None,
        description="Optional department filter for Super Admin.",
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[UserResponse]:
    """
    List manageable users in the authenticated user's organization.

    Super Admin can list Department Admin and Department User accounts
    across the organization, optionally filtering by department.
    Department Admin can list only Department User accounts in their
    assigned department.
    """

    role_code = current_user.role.code

    statement = (
        select(User)
        .join(Role, User.role_id == Role.id)
        .where(
            User.organization_id == current_user.organization_id,
            Role.code.in_(MANAGEABLE_ROLE_CODES),
        )
    )

    if role_code == "super_admin":
        if department_id is not None:
            await _get_active_department(
                department_id=department_id,
                organization_id=current_user.organization_id,
                db=db,
            )
            statement = statement.where(
                User.department_id == department_id,
            )

    elif role_code == "department_admin":
        if (
            department_id is not None
            and department_id != current_user.department_id
        ):
            _raise_not_authorized()

        statement = statement.where(
            User.department_id == current_user.department_id,
            Role.code == "department_user",
        )

    else:
        _raise_not_authorized()

    statement = statement.order_by(User.code)

    result = await db.execute(statement)
    return list(result.scalars().all())


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user within the authenticated user's scope",
)
async def create_user(
    user_data: UserCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """
    Create a Department User or Department Admin account.

    Department Admin can create Department User accounts only in their
    own department. Super Admin can create Department Admin or
    Department User accounts in any active department in their
    organization. Super Admin accounts cannot be created here.
    """

    requester_role = current_user.role.code

    if requester_role == "department_admin":
        if user_data.role_name != "department_user":
            _raise_not_authorized()

        if (
            user_data.department_id is not None
            and user_data.department_id != current_user.department_id
        ):
            _raise_not_authorized()

        effective_department_id = current_user.department_id

    elif requester_role == "super_admin":
        if user_data.role_name not in MANAGEABLE_ROLE_CODES:
            _raise_not_authorized()

        if user_data.department_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A department must be selected when creating this user.",
            )

        effective_department_id = user_data.department_id

    else:
        _raise_not_authorized()

    await _get_active_department(
        department_id=effective_department_id,
        organization_id=current_user.organization_id,
        db=db,
    )

    role_result = await db.execute(
        select(Role).where(Role.code == user_data.role_name)
    )
    selected_role = role_result.scalar_one_or_none()

    if selected_role is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The requested system role is not configured.",
        )

    duplicate_result = await db.execute(
        select(User.id).where(
            User.organization_id == current_user.organization_id,
            func.lower(User.email) == user_data.email,
        )
    )

    if duplicate_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists in the organization.",
        )

    new_user = User(
        organization_id=current_user.organization_id,
        department_id=effective_department_id,
        role_id=selected_role.id,
        full_name=user_data.full_name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        is_active=True,
        is_verified=False,
    )

    db.add(new_user)

    try:
        await db.commit()
        await db.refresh(new_user)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The user could not be created because a conflicting record already exists.",
        ) from None

    return new_user


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update a user's name or email",
)
async def update_user(
    user_id: UUID,
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update the profile fields of a user within the requester's scope."""

    target_user = await _get_managed_user(
        user_id=user_id,
        current_user=current_user,
        db=db,
    )

    update_fields = user_data.model_dump(exclude_unset=True)

    # Explicit null values must not overwrite non-nullable database fields.
    if any(value is None for value in update_fields.values()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Updated name and email fields cannot be null.",
        )

    if "email" in update_fields:
        duplicate_result = await db.execute(
            select(User.id).where(
                User.organization_id == current_user.organization_id,
                func.lower(User.email) == update_fields["email"],
                User.id != target_user.id,
            )
        )

        if duplicate_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email address already exists in the organization.",
            )

    for field, value in update_fields.items():
        setattr(target_user, field, value)

    try:
        await db.commit()
        await db.refresh(target_user)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The user could not be updated because a conflicting record already exists.",
        ) from None

    return target_user


@router.patch(
    "/{user_id}/password",
    status_code=status.HTTP_200_OK,
    summary="Reset a user's password",
)
async def reset_user_password(
    user_id: UUID,
    password_data: UserPasswordReset,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Hash and store a new password for a user within the requester's scope."""

    target_user = await _get_managed_user(
        user_id=user_id,
        current_user=current_user,
        db=db,
    )

    target_user.hashed_password = hash_password(
        password_data.new_password
    )

    await db.commit()

    return {"message": "User password has been reset successfully."}


@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
    summary="Activate or deactivate a user",
)
async def update_user_status(
    user_id: UUID,
    status_data: UserStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Change the active status of a user within the requester's scope."""

    target_user = await _get_managed_user(
        user_id=user_id,
        current_user=current_user,
        db=db,
    )

    target_user.is_active = status_data.is_active

    await db.commit()
    await db.refresh(target_user)

    return target_user
