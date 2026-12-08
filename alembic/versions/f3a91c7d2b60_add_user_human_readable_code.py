
"""Add human-readable codes to users.

Revision ID: f3a91c7d2b60
Revises: e6f063aae1f7
Create Date: 2026-12-04

Purpose:
Assign each user a unique human-readable code, such as USR-101.

Existing user records are preserved. Their codes are populated
during this migration, and PostgreSQL generates codes for new users.
"""

from alembic import op
import sqlalchemy as sa


# Alembic revision identifiers.
revision = "f3a91c7d2b60"
down_revision = "e6f063aae1f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add and populate the users.code column."""

    # Generate sequential user codes starting from USR-101.
    op.execute(
        "CREATE SEQUENCE user_code_seq START WITH 101"
    )

    # Add the column temporarily as nullable so existing users
    # can receive their codes before the column becomes mandatory.
    op.add_column(
        "users",
        sa.Column("code", sa.String(length=20), nullable=True),
    )

    # Assign a unique code to every existing user.
    op.execute(
        """
        UPDATE users
        SET code = 'USR-' || nextval('user_code_seq')
        """
    )

    # Make the column mandatory and configure automatic code generation.
    op.alter_column(
        "users",
        "code",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default=sa.text("'USR-' || nextval('user_code_seq')"),
    )

    # Prevent duplicate user codes.
    op.create_unique_constraint(
        "uq_users_code",
        "users",
        ["code"],
    )


def downgrade() -> None:
    """Remove the user code column and its sequence.

    This does not delete any user records.
    """

    op.drop_constraint(
        "uq_users_code",
        "users",
        type_="unique",
    )

    op.drop_column("users", "code")

    op.execute("DROP SEQUENCE user_code_seq")
