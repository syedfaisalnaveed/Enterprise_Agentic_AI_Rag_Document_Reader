"""
Purpose: We need to represent the company installation and its departments in PostgreSQL.


Organization Model — represents the company.

This design allows a Super Admin to configure departments without hard-coding department names into the application.
Organization
    |
    | One-to-Many
    |
    +---- Maintenance
    +---- Electrical
    +---- Production
    +---- Quality

"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Organization(Base):
    """Represents a company using this platform installation."""

    __tablename__ = "organizations"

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
            "'ORG-' || nextval('organization_code_seq')"
        ),
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        unique=True,
        index=True,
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

    departments: Mapped[list["Department"]] = relationship(
        "Department",
        back_populates="organization",
        cascade="all, delete-orphan",
    )

"""
*********************************************************************************************************************************************************************************

Verify that Python can import both models and that SQLAlchemy registers their tables in shared metadata.

> python -c "from app.models.organization import Organization; from app.database.base import Base; print('Model imported successfully'); print('Registered tables:', list(Base.metadata.tables.keys()))"
-------
Output:
-------
Models imported successfully
Registered tables: ['organizations']

****************************************************************************************************************

"""