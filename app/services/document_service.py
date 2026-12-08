"""
This service is the bridge between uploaded PDF files, your PostgreSQL database and the document-processing pipeline.

It will handle:
- PDF validation and file-size restrictions.
- SHA-256 hashing to identify duplicate content.
- Organization identification through Type → Department → Organization.
- Registration of new logical documents.
- Creation of document revisions when content changes.
- Organization-specific file storage.
- Processing-status updates (pending, processing, completed, failed).
- Preservation of previous document revisions.

One important design decision: the service will store files using relative paths in the database, while resolving those paths against your project storage directory.
This makes the storage arrangement more portable.


Document Service
================

Responsibilities:
- Validate uploaded PDF files.
- Calculate SHA-256 file hashes.
- Resolve organization ownership through Type -> Department.
- Register logical documents.
- Create and preserve document revisions.
- Store revision files in organization-specific directories.
- Update document revision processing statuses.

This service manages document registration and revision lifecycle.
Actual PDF extraction, chunking, embedding and vector storage
are coordinated separately by the document worker.

Document identity:
- A new upload creates a new logical document.
- A replacement upload must specify the existing document UUID.
- Filenames do not determine logical document identity.
- Each changed revision is stored as a separate physical file.
"""

import hashlib
import shutil
import uuid

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.department import Department
from app.models.document import Document
from app.models.document_revision import DocumentRevision
from app.models.type import Type


ALLOWED_PROCESSING_STATUSES = {
    "pending",
    "processing",
    "completed",
    "failed",
}


@dataclass
class DocumentRegistrationResult:
    """Result returned after registering a document."""

    document: Document
    revision: DocumentRevision
    document_created: bool
    revision_created: bool
    duplicate_content: bool


class DocumentService:
    """
    Manages document registration, revision creation and file storage.
    """

    def __init__(self, storage_path: Path | str | None = None):
        configured_path = (
            Path(storage_path)
            if storage_path is not None
            else Path(settings.document_storage_path)
        )

        if configured_path.is_absolute():
            self.storage_root = configured_path.resolve()
        else:
            project_root = Path(__file__).resolve().parents[2]
            self.storage_root = (
                project_root / configured_path
            ).resolve()

        self.max_upload_size_bytes = (
            settings.max_upload_size_mb * 1024 * 1024
        )

        self.storage_root.mkdir(
            parents=True,
            exist_ok=True,
        )

    # ---------------------------------------------------------
    # FILE VALIDATION
    # ---------------------------------------------------------

    def validate_pdf(self, file_path: Path | str) -> Path:
        """Validate an incoming PDF file."""

        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"Document file does not exist: {path}"
            )

        if not path.is_file():
            raise ValueError(
                "The supplied document path is not a file."
            )

        if path.suffix.lower() != ".pdf":
            raise ValueError(
                "Only PDF documents are currently supported."
            )

        file_size = path.stat().st_size

        if file_size <= 0:
            raise ValueError(
                "The uploaded document is empty."
            )

        if file_size > self.max_upload_size_bytes:
            raise ValueError(
                f"File exceeds the maximum upload size of "
                f"{settings.max_upload_size_mb} MB."
            )

        return path.resolve()

    # ---------------------------------------------------------
    # FILE INTEGRITY
    # ---------------------------------------------------------

    @staticmethod
    def calculate_file_hash(file_path: Path) -> str:
        """Calculate a SHA-256 hash without loading the whole file."""

        sha256 = hashlib.sha256()

        with file_path.open("rb") as file:
            for block in iter(
                lambda: file.read(1024 * 1024),
                b"",
            ):
                sha256.update(block)

        return sha256.hexdigest()

    # ---------------------------------------------------------
    # FILE AND PATH HELPERS
    # ---------------------------------------------------------

    @staticmethod
    def _safe_filename(filename: str) -> str:
        """Remove directory components from an uploaded filename."""

        safe_name = str(filename).replace("\\", "/").rsplit(
            "/",
            maxsplit=1,
        )[-1].strip()

        if not safe_name or safe_name in {".", ".."}:
            raise ValueError("Invalid document filename.")

        if len(safe_name) > 255:
            raise ValueError(
                "Document filename cannot exceed 255 characters."
            )

        if Path(safe_name).suffix.lower() != ".pdf":
            raise ValueError(
                "Only PDF filenames are currently supported."
            )

        return safe_name

    @staticmethod
    def _build_source_path(
        organization_id: uuid.UUID,
        type_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> str:
        """
        Build a stable logical path for document identification.

        The path is based on the document UUID, not its filename.
        It therefore remains unchanged when a document receives
        a replacement revision with a different filename.
        """

        return PurePosixPath(
            "organizations",
            str(organization_id),
            "types",
            str(type_id),
            "documents",
            str(document_id),
        ).as_posix()

    def _build_revision_storage_path(
        self,
        organization_id: uuid.UUID,
        type_id: uuid.UUID,
        document_id: uuid.UUID,
        revision_number: int,
        filename: str,
    ) -> str:
        """Build a unique relative path for each physical revision."""

        return PurePosixPath(
            str(organization_id),
            "types",
            str(type_id),
            str(document_id),
            "revisions",
            f"{revision_number:06d}_{filename}",
        ).as_posix()

    def resolve_storage_path(
        self,
        storage_path: str,
    ) -> Path:
        """
        Resolve a database storage path safely.

        Absolute paths and paths escaping the configured storage
        directory are rejected.
        """

        relative_path = Path(storage_path)

        if relative_path.is_absolute():
            raise ValueError(
                "Stored document paths must be relative."
            )

        resolved_path = (
            self.storage_root / relative_path
        ).resolve()

        if not resolved_path.is_relative_to(
            self.storage_root
        ):
            raise ValueError(
                "Invalid document storage path."
            )

        return resolved_path

    def _store_revision_file(
        self,
        source_file: Path,
        storage_path: str,
    ) -> Path:
        """Copy a PDF into its permanent revision directory."""

        destination = self.resolve_storage_path(storage_path)

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_path = destination.with_name(
            destination.name + ".tmp"
        )

        try:
            shutil.copy2(
                source_file,
                temporary_path,
            )

            temporary_path.replace(destination)

        except Exception:
            if temporary_path.exists():
                temporary_path.unlink()

            raise

        return destination

    # ---------------------------------------------------------
    # DOCUMENT REGISTRATION AND REVISION MANAGEMENT
    # ---------------------------------------------------------

    async def register_document(
        self,
        session: AsyncSession,
        file_path: Path | str,
        type_id: uuid.UUID,
        title: str | None = None,
        original_filename: str | None = None,
        created_by_user_id: uuid.UUID | None = None,
        existing_document_id: uuid.UUID | None = None,
    ) -> DocumentRegistrationResult:
        """
        Register a new logical document or create a revision.

        New document:
            Leave existing_document_id as None.
            A new Document record and REV-001 are created.

        Replacement document:
            Supply the UUID of the existing Document.
            A new revision is added to that logical document,
            even if the uploaded filename has changed.

        The service owns the database commit for this operation.

        If the latest revision has identical content, no unnecessary
        revision is created.
        """

        source_file = self.validate_pdf(file_path)

        filename = self._safe_filename(
            original_filename or source_file.name
        )

        requested_title = (
            title.strip()
            if title and title.strip()
            else None
        )

        if requested_title and len(requested_title) > 250:
            raise ValueError(
                "Document title cannot exceed 250 characters."
            )

        file_hash = self.calculate_file_hash(source_file)

        if not isinstance(type_id, uuid.UUID):
            raise ValueError("type_id must be a UUID.")

        if (
            created_by_user_id is not None
            and not isinstance(created_by_user_id, uuid.UUID)
        ):
            raise ValueError(
                "created_by_user_id must be a UUID or None."
            )

        if (
            existing_document_id is not None
            and not isinstance(existing_document_id, uuid.UUID)
        ):
            raise ValueError(
                "existing_document_id must be a UUID or None."
            )

        stored_file: Path | None = None

        try:
            # Resolve the organization through:
            # Type -> Department -> Organization.

            type_statement = (
                select(Type)
                .options(
                    selectinload(Type.department).selectinload(
                        Department.organization
                    )
                )
                .where(Type.id == type_id)
            )

            type_record = await session.scalar(
                type_statement
            )

            if type_record is None:
                raise ValueError(
                    "The supplied Type does not exist."
                )

            if not type_record.is_active:
                raise ValueError(
                    "Cannot register documents under an inactive Type."
                )

            department = type_record.department

            if department is None or not department.is_active:
                raise ValueError(
                    "The Type does not belong to an active Department."
                )

            organization = department.organization

            if organization is None:
                raise ValueError(
                    "The Department has no associated Organization."
                )

            organization_id = organization.id

            # -------------------------------------------------
            # IDENTIFY THE LOGICAL DOCUMENT
            # -------------------------------------------------

            document_created = False
            revision_created = False
            duplicate_content = False

            if existing_document_id is not None:
                # The caller explicitly selected an existing document.
                # Lock its database row to protect revision numbering
                # against concurrent replacement uploads.

                document_statement = (
                    select(Document)
                    .options(
                        selectinload(Document.revisions)
                    )
                    .where(
                        Document.id == existing_document_id,
                        Document.type_id == type_id,
                    )
                    .with_for_update()
                )

                document = await session.scalar(
                    document_statement
                )

                if document is None:
                    raise ValueError(
                        "The selected document does not exist "
                        "under the supplied Type."
                    )

                if not document.is_active:
                    raise ValueError(
                        "Cannot create a revision for an inactive document."
                    )

                # Preserve the logical document title unless the
                # caller explicitly supplies a replacement title.

                document_title = (
                    requested_title
                    if requested_title is not None
                    else document.title
                )

            else:
                # No existing document was selected.
                # Therefore, this upload always creates a new
                # logical document, regardless of its filename.

                document_title = (
                    requested_title
                    if requested_title is not None
                    else Path(filename).stem
                )

                document_id = uuid.uuid4()

                logical_source_path = self._build_source_path(
                    organization_id=organization_id,
                    type_id=type_id,
                    document_id=document_id,
                )

                document = Document(
                    id=document_id,
                    type_id=type_id,
                    title=document_title,
                    original_filename=filename,
                    source_path=logical_source_path,
                    current_revision_number=0,
                    is_active=True,
                )

                session.add(document)

                await session.flush()

                document_created = True

            # -------------------------------------------------
            # CHECK THE LATEST REVISION
            # -------------------------------------------------

            # A newly created document cannot have previous revisions.
            # Avoid accessing its unloaded revisions relationship.
            # Existing documents have their revisions eagerly loaded
            # by the document query above.

            if document_created:
                latest_revision = None
            else:
                latest_revision = max(
                    document.revisions,
                    key=lambda revision: revision.revision_number,
                    default=None,
                )

            # Identical content does not need another revision.
            # This check is performed only within the selected
            # logical document, never across unrelated documents.

            if (
                latest_revision is not None
                and latest_revision.file_hash == file_hash
            ):
                duplicate_content = True

                # Permit retry of a previously failed revision.
                if latest_revision.processing_status == "failed":
                    latest_revision.processing_status = "pending"
                    latest_revision.error_message = None

                    await session.commit()

                return DocumentRegistrationResult(
                    document=document,
                    revision=latest_revision,
                    document_created=False,
                    revision_created=False,
                    duplicate_content=True,
                )

            revision_number = (
                document.current_revision_number + 1
            )

            # -------------------------------------------------
            # STORE THE PHYSICAL REVISION FILE
            # -------------------------------------------------

            relative_storage_path = (
                self._build_revision_storage_path(
                    organization_id=organization_id,
                    type_id=type_id,
                    document_id=document.id,
                    revision_number=revision_number,
                    filename=filename,
                )
            )

            stored_file = self._store_revision_file(
                source_file,
                relative_storage_path,
            )

            # -------------------------------------------------
            # CREATE THE DATABASE REVISION RECORD
            # -------------------------------------------------

            revision = DocumentRevision(
                document_id=document.id,
                revision_number=revision_number,
                file_hash=file_hash,
                storage_path=relative_storage_path,
                mime_type="application/pdf",
                file_size_bytes=source_file.stat().st_size,
                processing_status="pending",
                error_message=None,
                created_by_user_id=created_by_user_id,
            )

            session.add(revision)

            document.current_revision_number = revision_number
            document.original_filename = filename
            document.title = document_title

            await session.commit()

            revision_created = True

            return DocumentRegistrationResult(
                document=document,
                revision=revision,
                document_created=document_created,
                revision_created=revision_created,
                duplicate_content=duplicate_content,
            )

        except Exception:
            await session.rollback()

            # Remove the newly copied file if database registration fails.
            if stored_file is not None and stored_file.exists():
                stored_file.unlink()

            raise

    # ---------------------------------------------------------
    # PROCESSING STATUS MANAGEMENT
    # ---------------------------------------------------------

    async def update_revision_status(
        self,
        session: AsyncSession,
        revision_id: uuid.UUID,
        status: str,
        error_message: str | None = None,
    ) -> DocumentRevision:
        """
        Update the processing status of a document revision.

        Allowed statuses:
        pending, processing, completed, failed.
        """

        if status not in ALLOWED_PROCESSING_STATUSES:
            raise ValueError(
                f"Unsupported processing status: {status}"
            )

        revision = await session.get(
            DocumentRevision,
            revision_id,
        )

        if revision is None:
            raise ValueError(
                f"Document revision not found: {revision_id}"
            )

        revision.processing_status = status

        if status == "failed":
            revision.error_message = (
                error_message or "Document processing failed."
            )[:5000]
        else:
            revision.error_message = None

        try:
            await session.commit()
            return revision

        except Exception:
            await session.rollback()
            raise

    # ---------------------------------------------------------
    # CONVENIENCE STATUS METHODS
    # ---------------------------------------------------------

    async def mark_revision_processing(
        self,
        session: AsyncSession,
        revision_id: uuid.UUID,
    ) -> DocumentRevision:
        """Mark a revision as currently processing."""

        return await self.update_revision_status(
            session,
            revision_id,
            "processing",
        )

    async def mark_revision_completed(
        self,
        session: AsyncSession,
        revision_id: uuid.UUID,
    ) -> DocumentRevision:
        """Mark a revision as successfully processed."""

        return await self.update_revision_status(
            session,
            revision_id,
            "completed",
        )

    async def mark_revision_failed(
        self,
        session: AsyncSession,
        revision_id: uuid.UUID,
        error_message: str,
    ) -> DocumentRevision:
        """Mark a revision as failed and preserve its error details."""

        return await self.update_revision_status(
            session,
            revision_id,
            "failed",
            error_message,
        )