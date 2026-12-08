
"""
Authentication and security utilities.

Purpose:
Centralize password hashing, password verification,
JWT access-token creation, and JWT validation.

Responsibilities:
- Hash passwords securely using Argon2.
- Verify submitted passwords against stored password hashes.
- Generate signed JWT access tokens.
- Validate JWT signatures, expiration, and token type.

This module does not:
- Register users.
- Authenticate users against the database.
- Enforce user roles or organization permissions.
- Manage database sessions.

Those responsibilities belong to the authentication service
and FastAPI authentication dependencies.
"""

from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import settings


# ---------------------------------------------------------
# Password hashing configuration
# ---------------------------------------------------------

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """
    Generate a secure password hash.

    Args:
        password:
            Plain-text password supplied during registration.

    Returns:
        Argon2 password hash suitable for database storage.
    """
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """
    Verify a submitted password against its stored hash.

    Args:
        plain_password:
            Password submitted during login.

        hashed_password:
            Previously stored password hash.

    Returns:
        True if the password matches; otherwise False.
    """
    return password_hash.verify(
        plain_password,
        hashed_password,
    )


# ---------------------------------------------------------
# JWT configuration
# ---------------------------------------------------------

ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = (
    settings.access_token_expire_minutes
)


# ---------------------------------------------------------
# Access-token creation
# ---------------------------------------------------------

def create_access_token(
    subject: str,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Create a signed JWT access token.

    Args:
        subject:
            Unique identifier of the authenticated user.

        expires_delta:
            Optional custom token lifetime.

    Returns:
        Encoded JWT access token.
    """
    now = datetime.now(timezone.utc)

    expires_at = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )
    )

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(
        payload,
        settings.secret_key.get_secret_value(),
        algorithm=ALGORITHM,
    )


# ---------------------------------------------------------
# Access-token verification
# ---------------------------------------------------------

def decode_access_token(
    token: str,
) -> dict | None:
    """
    Verify and decode a JWT access token.

    Args:
        token:
            Encoded JWT access token.

    Returns:
        Decoded token payload when valid.
        None when the token is invalid or expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            options={
                "require": ["sub", "iat", "exp", "type"],
            },
        )

        if payload.get("type") != "access":
            return None

        if not isinstance(payload.get("sub"), str):
            return None

        if not payload["sub"].strip():
            return None

        return payload

    except InvalidTokenError:
        return None

"""
TEST AUTHENTICATION
------------------

> python -c "from app.core.security import hash_password, verify_password, create_access_token, decode_access_token; h=hash_password('TestPassword123!'); t=create_access_token('test-user-id'); print('Password hashing:', bool(h)); print('Correct password:', verify_password('TestPassword123!', h)); print('Incorrect password:', verify_password('WrongPassword123!', h)); print('JWT subject:', decode_access_token(t)['sub'])"

OUTPUT:
-------
Password hashing: True
Correct password: True
Incorrect password: False
JWT subject: test-user-id

COMMENTS:
---------
we have verified
- Passwords are hashed using the configured Argon2 password-hashing implementation.
- Correct passwords are accepted; incorrect passwords are rejected.
- JWT access tokens are created and decoded successfully.
- The decoded token contains the expected user subject.



"""

