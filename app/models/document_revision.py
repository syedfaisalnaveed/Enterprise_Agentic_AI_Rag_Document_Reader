"""
Purpose: Every time a document is uploaded, replaced, or modified, we need to preserve its previous version 
         and record the new one. This model provides that revision history.

         This is closely associated with document model

"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class DocumentRevision(Base):
    """Stores an individual version of an uploaded document."""

    __tablename__ = "document_revisions"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "revision_number",
            name="uq_document_revision_number",
        ),
        CheckConstraint(
            "revision_number > 0",
            name="ck_document_revision_positive_number",
        ),
        CheckConstraint(
            "file_size_bytes >= 0",
            name="ck_document_revision_file_size",
        ),
        CheckConstraint(
            "processing_status IN "
            "('pending', 'processing', 'completed', 'failed')",
            name="ck_document_revision_processing_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    revision_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    file_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    storage_path: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )

    mime_type: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    file_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    processing_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
        index=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    document: Mapped["Document"] = relationship(
        "Document",
        back_populates="revisions",
    )

"""

The database constraints prevent duplicate revision numbers, invalid file sizes, and unsupported processing statuses.

Important: The original document and its revisions serve different purposes. Document tracks the logical file, while DocumentRevision preserves each physical file version.


"""