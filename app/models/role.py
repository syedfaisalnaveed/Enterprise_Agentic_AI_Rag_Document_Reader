"""
Purpose: Define the three approved access roles in our application.

We will store roles in PostgreSQL rather than hard-code role definitions throughout the application. This makes role assignment and authorization easier to manage.

Understanding the three roles
Role code	                Access scope
-----------------           --------------------------------------------------
super_admin	                Organization-wide administration
department_admin	        Administration of assigned department
department_user	            Troubleshooting access within assigned department

"""


import uuid                     # uuid: Generates unique identifiers for database records.
from datetime import datetime   

from sqlalchemy import Boolean, DateTime, String, func      # These are SQLAlchemy components used to define database columns:
from sqlalchemy.dialects.postgresql import UUID             # imports PostgreSQL's UUID data type. We use UUIDs instead of sequential integer IDs.
from sqlalchemy.orm import Mapped, mapped_column

"""
Mapped: Defines the Python type associated with an ORM attribute.
mapped_column: Defines the actual database column and its properties.

"""

from app.database.base import Base                          # Imports our shared SQLAlchemy base class. Every ORM model inherits from this class so SQLAlchemy can register its table.


class Role(Base):
    """Defines the access roles available in the platform."""

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    is_system_role: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
