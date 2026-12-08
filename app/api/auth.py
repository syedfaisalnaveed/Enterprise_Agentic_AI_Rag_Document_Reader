
"""
Authentication API routes.

Purpose:
Expose user authentication endpoints through FastAPI.

Endpoints:
- POST /auth/login: authenticate a user and issue a JWT access token.
- GET /auth/me: retrieve the currently authenticated user's information.

Authentication logic belongs to app.services.auth_service.
JWT validation belongs to app.api.deps.
Password and token operations belong to app.core.security.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token
from app.database.session import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse
from app.services.auth_service import authenticate_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue access token",
)
async def login(
    credentials: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Authenticate a user and return a JWT access token.

    Login uses the selected organization, department,
    human-readable user code, and password.
    """

    user = await authenticate_user(
        db=db,
        organization_id=credentials.organization_id,
        department_id=credentials.department_id,
        user_code=credentials.user_code,
        password=credentials.password.get_secret_value(),
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid login credentials or account access.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    expires_in = settings.access_token_expire_minutes * 60

    access_token = create_access_token(
        subject=str(user.id),
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
    )


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user",
)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    """
    Return the current authenticated user's identity and role.

    User information is retrieved from PostgreSQL through
    the existing JWT authentication dependency.
    """

    return {
        "id": str(current_user.id),
        "code": current_user.code,
        "role": current_user.role.code,
        "organization_id": str(current_user.organization_id),
        "department_id": (
            str(current_user.department_id)
            if current_user.department_id
            else None
        ),
        "organization_name": current_user.organization.name,
        "department_name": (
            current_user.department.name
            if current_user.department
            else None
        ),
    }
