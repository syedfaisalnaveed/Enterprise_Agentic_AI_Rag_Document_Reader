"""
Purpose: The complete Department ORM model into its own module. This gives the Department model an independent file while retaining its relationship with Organization.

Department Model — represents departments such as Maintenance, Electrical, Production, etc.
The relationship will be one-to-many: one organization can have multiple departments.

"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Department(Base):
    """Represents a department within an organization."""

    __tablename__ = "departments"

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "name",
            name="uq_department_organization_name",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
        server_default=text(
            "'DEP-' || nextval('department_code_seq')"
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="departments",
    )



"""
*********************************************************************************************************************************************************************************

Verify that Python can import both models and that SQLAlchemy registers their tables in shared metadata.

> python -c "from app.models.department import Department; from app.database.base import Base; print('Models imported successfully'); print('Registered tables:', list(Base.metadata.tables.keys()))"
-------
Output:
-------
Model imported successfully
Registered tables: ['departments']

****************************************************************************************************************
"""