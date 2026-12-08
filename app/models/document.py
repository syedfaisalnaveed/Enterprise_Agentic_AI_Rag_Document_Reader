
"""
Purpose:
This model represents a logical document associated with a configurable
Type within a department.

Document and DocumentRevision serve different purposes:

Document:
- id:                       UUID primary key.
- code:                     Automatically generated human-readable code.
- type_id:                  Foreign key to types.id.
- title:                    Document title.
- original_filename:        Original uploaded filename.
- source_path:              Relative path used to identify the source file
                            for synchronization.
- current_revision_number:  Latest revision number.
- is_active:                Document lifecycle status.
- created_at, updated_at:   Document creation and modification timestamps.

DocumentRevision:
- id:                       UUID primary key.
- document_id:              Foreign key to documents.id.
- revision_number:           Sequential number within the document.
- file_hash:                 SHA-256 hash to detect file changes.
- storage_path:              Path to the stored revision file.
- mime_type:                 File format.
- file_size_bytes:           File size.
- processing_status:         Pending, processing, completed, or failed.
- error_message:             Processing failure details, if any.
- created_by_user_id:        User who uploaded the revision, where applicable.
- created_at:                Revision creation time.

Human-readable document codes:
- DOC-101
- DOC-102
- DOC-103

The code is generated automatically by a PostgreSQL sequence.
The UUID remains the internal primary key and is used for relationships.

Document revisions retain their existing revision_number.
For example, DOC-101 can have revisions REV-001, REV-002, and REV-003.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Document(Base):
    """Represents a logical document associated with a Type."""

    __tablename__ = "documents"

    __table_args__ = (
        UniqueConstraint(
            "type_id",
            "source_path",
            name="uq_document_type_source_path",
        ),
    )

    # Internal database identifier.
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Human-readable document code generated automatically by PostgreSQL.
    # Example: DOC-101, DOC-102, DOC-103.
    code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
        server_default=text(
            "'DOC-' || nextval('document_code_seq')"
        ),
    )

    # The configurable Type to which this document belongs.
    type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("types.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # Descriptive document title.
    title: Mapped[str] = mapped_column(
        String(250),
        nullable=False,
    )

    # Original filename supplied during upload.
    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Relative path used to identify the logical document for synchronization.
    source_path: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )

    # Tracks the latest revision number belonging to this document.
    current_revision_number: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    # Indicates whether the document is active.
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # Timestamp when the logical document was created.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Timestamp when the document record was last updated.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationship to the configurable Type.
    type: Mapped["Type"] = relationship("Type")

    # One document can have multiple revisions.
    # Revisions are ordered by their sequential revision numbers.
    revisions: Mapped[list["DocumentRevision"]] = relationship(
        "DocumentRevision",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentRevision.revision_number",
    )
