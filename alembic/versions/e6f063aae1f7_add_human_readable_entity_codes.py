
"""
Purpose:
Add automatically generated, human-readable codes to the main
administrative and document entities.

New codes:
- Organization: ORG-101, ORG-102, ORG-103
- Department:   DEP-101, DEP-102, DEP-103
- Type:         TYP-101, TYP-102, TYP-103
- Document:     DOC-101, DOC-102, DOC-103

Design:
- Existing UUID primary keys remain unchanged.
- PostgreSQL sequences generate the numeric portions of codes.
- Each entity has an independent sequence starting at 101.
- Existing records receive codes during migration.
- New records receive codes automatically through server defaults.
- All codes are unique and non-null.

Revision ID: e6f063aae1f7
Revises: e24bf231add3
Create Date: 2026-12-02 14:37:53.635169
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers, used by Alembic.
revision: str = "e6f063aae1f7"
down_revision: Union[str, Sequence[str], None] = "e24bf231add3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Apply the human-readable code changes.

    Create the sequences first, add nullable code columns,
    backfill existing records, and then enforce the constraints
    and server defaults required for future records.
    """

    # ---------------------------------------------------------
    # 1. Create independent PostgreSQL sequences.
    # ---------------------------------------------------------
    # SQLAlchemy's CreateSequence is executed through Alembic.
    # Each sequence starts at 101.

    op.execute(
        sa.schema.CreateSequence(
            sa.Sequence("organization_code_seq", start=101)
        )
    )

    op.execute(
        sa.schema.CreateSequence(
            sa.Sequence("department_code_seq", start=101)
        )
    )

    op.execute(
        sa.schema.CreateSequence(
            sa.Sequence("type_code_seq", start=101)
        )
    )

    op.execute(
        sa.schema.CreateSequence(
            sa.Sequence("document_code_seq", start=101)
        )
    )

    # ---------------------------------------------------------
    # 2. Add nullable code columns.
    # ---------------------------------------------------------
    # Existing records must be populated before NOT NULL
    # constraints can safely be applied.

    op.add_column(
        "organizations",
        sa.Column("code", sa.String(length=20), nullable=True),
    )

    op.add_column(
        "departments",
        sa.Column("code", sa.String(length=20), nullable=True),
    )

    op.add_column(
        "types",
        sa.Column("code", sa.String(length=20), nullable=True),
    )

    op.add_column(
        "documents",
        sa.Column("code", sa.String(length=20), nullable=True),
    )

    # ---------------------------------------------------------
    # 3. Generate codes for existing records.
    # ---------------------------------------------------------
    # nextval() obtains a unique number from the corresponding
    # sequence for each existing record.

    op.execute(
        sa.text(
            """
            UPDATE organizations
            SET code = 'ORG-' || nextval('organization_code_seq')
            """
        )
    )

    op.execute(
        sa.text(
            """
            UPDATE departments
            SET code = 'DEP-' || nextval('department_code_seq')
            """
        )
    )

    op.execute(
        sa.text(
            """
            UPDATE types
            SET code = 'TYP-' || nextval('type_code_seq')
            """
        )
    )

    op.execute(
        sa.text(
            """
            UPDATE documents
            SET code = 'DOC-' || nextval('document_code_seq')
            """
        )
    )

    # ---------------------------------------------------------
    # 4. Enforce NOT NULL and automatic generation.
    # ---------------------------------------------------------
    # Server defaults generate codes automatically when new
    # records are inserted without an explicitly supplied code.

    op.alter_column(
        "organizations",
        "code",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default=sa.text(
            "'ORG-' || nextval('organization_code_seq')"
        ),
    )

    op.alter_column(
        "departments",
        "code",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default=sa.text(
            "'DEP-' || nextval('department_code_seq')"
        ),
    )

    op.alter_column(
        "types",
        "code",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default=sa.text(
            "'TYP-' || nextval('type_code_seq')"
        ),
    )

    op.alter_column(
        "documents",
        "code",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default=sa.text(
            "'DOC-' || nextval('document_code_seq')"
        ),
    )

    # ---------------------------------------------------------
    # 5. Enforce unique codes.
    # ---------------------------------------------------------
    # Each entity table must have unique human-readable codes.

    op.create_unique_constraint(
        "uq_organizations_code",
        "organizations",
        ["code"],
    )

    op.create_unique_constraint(
        "uq_departments_code",
        "departments",
        ["code"],
    )

    op.create_unique_constraint(
        "uq_types_code",
        "types",
        ["code"],
    )

    op.create_unique_constraint(
        "uq_documents_code",
        "documents",
        ["code"],
    )


def downgrade() -> None:
    """
    Reverse the human-readable code changes.

    Original UUID primary keys and entity data are preserved.
    Only the added codes, constraints, and sequences are removed.
    """

    # ---------------------------------------------------------
    # 1. Remove unique constraints.
    # ---------------------------------------------------------

    op.drop_constraint(
        "uq_documents_code",
        "documents",
        type_="unique",
    )

    op.drop_constraint(
        "uq_types_code",
        "types",
        type_="unique",
    )

    op.drop_constraint(
        "uq_departments_code",
        "departments",
        type_="unique",
    )

    op.drop_constraint(
        "uq_organizations_code",
        "organizations",
        type_="unique",
    )

    # ---------------------------------------------------------
    # 2. Remove code columns.
    # ---------------------------------------------------------

    op.drop_column("documents", "code")
    op.drop_column("types", "code")
    op.drop_column("departments", "code")
    op.drop_column("organizations", "code")

    # ---------------------------------------------------------
    # 3. Remove PostgreSQL sequences.
    # ---------------------------------------------------------
    # Use SQLAlchemy's DropSequence through Alembic.

    op.execute(
        sa.schema.DropSequence(sa.Sequence("document_code_seq"))
    )

    op.execute(
        sa.schema.DropSequence(sa.Sequence("type_code_seq"))
    )

    op.execute(
        sa.schema.DropSequence(sa.Sequence("department_code_seq"))
    )

    op.execute(
        sa.schema.DropSequence(sa.Sequence("organization_code_seq"))
    )
