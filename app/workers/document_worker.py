
"""
Background worker for document revision processing.

Coordinates:
1. Revision retrieval and ownership validation.
2. PDF extraction and chunking.
3. Embedding generation.
4. Qdrant vector storage.
5. Revision processing-status updates.

Database operations are asynchronous.
PDF processing, embedding, and Qdrant operations run in a
background thread.

What does document_worker.py do?
Think of it as the manager of the document-processing process.

It does not extract PDF text itself, generate embeddings itself,
or save vectors itself. It calls the existing files that perform
those tasks.

There are three important parts:
Method                              What it does
----------------------------------  ------------------------------------------
_load_revision_context()            Gets the PDF location and its ownership
                                    information from the database.
_process_document_sync()            Calls the pipeline, embedding service and
                                    vector store.
process_revision()                   Controls the overall process and updates
                                    the revision status.

The remaining code supports these three operations.
"""

import asyncio
import uuid

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database.session import AsyncSessionLocal
from app.ingestion.pipeline import DocumentIngestionPipeline
from app.models import (
    Department,
    Document,
    DocumentRevision,
    Type,
)
from app.services.document_service import DocumentService
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore


@dataclass(frozen=True)
class RevisionContext:
    """Database information required for processing a revision."""

    revision_id: str
    document_id: str
    organization_id: str
    department_id: str
    type_id: str
    storage_path: str
    processing_status: str


@dataclass(frozen=True)
class DocumentWorkerResult:
    """Outcome of a background document-processing operation."""

    revision_id: str
    status: str
    total_pages: int = 0
    total_chunks: int = 0
    stored_vectors: int = 0
    message: str | None = None


class DocumentWorker:
    """
    Processes registered document revisions.

    A worker instance should be shared by the application
    rather than created independently for every request.

    The worker receives the same VectorStore instance used by
    RetrievalService. It must not create or close another local
    Qdrant client.
    """

    def __init__(
        self,
        document_service: DocumentService | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:

        self.document_service = (
            document_service or DocumentService()
        )

        # Reuse the Qdrant client already owned by RetrievalService.
        self.vector_store = vector_store

        # Prevent simultaneous processing by this worker instance.
        self._processing_lock = asyncio.Lock()

    async def _load_revision_context(
        self,
        revision_id: uuid.UUID,
    ) -> RevisionContext:
        """
        Load revision details and its ownership hierarchy.

        All required relationships are eagerly loaded so that
        no database access is needed after the session closes.
        """

        statement = (
            select(DocumentRevision)
            .where(DocumentRevision.id == revision_id)
            .options(
                selectinload(DocumentRevision.document)
                .selectinload(Document.type)
                .selectinload(Type.department)
                .selectinload(Department.organization)
            )
        )

        async with AsyncSessionLocal() as session:
            result = await session.execute(statement)

            revision = result.scalar_one_or_none()

            if revision is None:
                raise ValueError(
                    f"Document revision not found: {revision_id}"
                )

            document = revision.document
            type_record = document.type
            department = type_record.department
            organization = department.organization

            if not type_record.is_active:
                raise ValueError(
                    "Cannot process a document belonging "
                    "to an inactive Type."
                )

            if not department.is_active:
                raise ValueError(
                    "Cannot process a document belonging "
                    "to an inactive Department."
                )

            return RevisionContext(
                revision_id=str(revision.id),
                document_id=str(document.id),
                organization_id=str(organization.id),
                department_id=str(department.id),
                type_id=str(type_record.id),
                storage_path=revision.storage_path,
                processing_status=revision.processing_status,
            )

    async def _update_status(
        self,
        revision_id: uuid.UUID,
        status: str,
        error_message: str | None = None,
    ) -> None:
        """Update revision status using a separate DB session."""

        async with AsyncSessionLocal() as session:
            await self.document_service.update_revision_status(
                session=session,
                revision_id=revision_id,
                status=status,
                error_message=error_message,
            )

    def _process_document_sync(
        self,
        context: RevisionContext,
    ) -> DocumentWorkerResult:
        """
        Execute extraction, chunking, embedding and vector storage.

        This method runs in a background thread.

        The existing shared VectorStore is used for Qdrant
        operations. This method does not open or close a client.
        """

        file_path = (
            self.document_service.resolve_storage_path(
                context.storage_path
            )
        )

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Stored PDF file not found: {file_path}"
            )

        # Step 1: Extract PDF content and create text chunks.
        pipeline = DocumentIngestionPipeline()

        ingestion_result = pipeline.process_pdf(
            file_path,
            document_id=context.document_id,
            revision_id=context.revision_id,
        )

        chunks = ingestion_result.chunks

        if not chunks:
            raise ValueError(
                "PDF processing produced no text chunks. "
                "The revision cannot be indexed."
            )

        # Step 2: Generate embeddings for extracted chunks.
        embedding_service = EmbeddingService()

        embedded_chunks = (
            embedding_service.embed_chunks(chunks)
        )

        # Step 3: Use the shared Qdrant VectorStore.
        if self.vector_store is None:
            raise RuntimeError(
                "Shared Qdrant VectorStore has not been configured."
            )

        stored_vectors = self.vector_store.upsert_embeddings(
            embedded_chunks,
            organization_id=context.organization_id,
            department_id=context.department_id,
            type_id=context.type_id,
        )

        if stored_vectors != len(chunks):
            raise RuntimeError(
                "Stored vector count does not match "
                "the number of document chunks."
            )

        return DocumentWorkerResult(
            revision_id=context.revision_id,
            status="completed",
            total_pages=ingestion_result.total_pages,
            total_chunks=len(chunks),
            stored_vectors=stored_vectors,
            message="Document revision processed successfully.",
        )

    async def process_revision(
        self,
        revision_id: uuid.UUID | str,
    ) -> DocumentWorkerResult:
        """
        Process one registered document revision.

        Pending and failed revisions can be processed.
        Completed and currently processing revisions are skipped.
        """

        revision_uuid = uuid.UUID(str(revision_id))

        async with self._processing_lock:

            context = await self._load_revision_context(
                revision_uuid
            )

            if context.processing_status == "completed":
                return DocumentWorkerResult(
                    revision_id=context.revision_id,
                    status="skipped",
                    message="Revision has already been completed.",
                )

            if context.processing_status == "processing":
                return DocumentWorkerResult(
                    revision_id=context.revision_id,
                    status="skipped",
                    message="Revision is already being processed.",
                )

            if context.processing_status not in (
                "pending",
                "failed",
            ):
                raise ValueError(
                    "Unsupported revision processing status: "
                    f"{context.processing_status}"
                )

            await self._update_status(
                revision_uuid,
                "processing",
            )

            try:
                result = await asyncio.to_thread(
                    self._process_document_sync,
                    context,
                )

            except Exception as exc:
                error_message = (
                    f"{type(exc).__name__}: {exc}"
                )[:2000]

                await self._update_status(
                    revision_uuid,
                    "failed",
                    error_message,
                )

                return DocumentWorkerResult(
                    revision_id=context.revision_id,
                    status="failed",
                    message=error_message,
                )

            await self._update_status(
                revision_uuid,
                "completed",
            )

            return result
