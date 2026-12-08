"""
We will now implement the generic Type model. This is important because documents across every department will be associated with a Type,

Purpose of this model:
- Each Type belongs to one department.
- Each department can have multiple Types.
- Type names must be unique within their department.
- A Maintenance Type can represent a machine 1, machine 2 etc; 
- Another department can use Types for its own equipment or document-bearing entities.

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


class Type(Base):
    """Represents a configurable document-bearing entity within a department."""

    __tablename__ = "types"

    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "name",
            name="uq_type_department_name",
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
            "'TYP-' || nextval('type_code_seq')"
        ),
    )

    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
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

    department: Mapped["Department"] = relationship("Department")

"""
Why these fields?
- department_id: identifies which department owns the Type.
- name: stores the actual entity name, such as CNC Machine 01.
- description: optional additional information.
- is_active: allows an entity to be deactivated without deleting its historical records.
- created_at: records when it was created.
- UniqueConstraint: prevents duplicate Type names within the same department.

******************************
Verify model imports and types
******************************
> python -c "from app.models.type import Type; from app.database.base import Base; print('Type model imported successfully'); print('Registered tables:', sorted(Base.metadata.tables.keys()))"

-------
Output:
-------
Type model imported successfully
Registered tables: ['types']


"""
