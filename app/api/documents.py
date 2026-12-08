
"""
Purpose:
Provides the document upload, document-library, and processing-status APIs.

Responsibilities:
- Accept PDF uploads.
- Authenticate the requesting user.
- Enforce organization and department access.
- Register documents and revisions through DocumentService.
- Schedule document processing through DocumentWorker.
- Retrieve the latest processing status of a document revision.
- List documents under a Type, showing only their latest revisions.
"""

import tempfile
import uuid

from datetime import datetime
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models import Department, Type, User
from app.models.document import Document
from app.models.document_revision import DocumentRevision
from app.services.document_service import DocumentService


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)


class DocumentUploadResponse(BaseModel):
    """Response returned after accepting a document upload."""

    document_id: uuid.UUID
    document_code: str
    revision_id: uuid.UUID
    revision_number: int
    processing_status: str
    document_created: bool
    revision_created: bool
    duplicate_content: bool
    message: str


class DocumentStatusResponse(BaseModel):
    """Latest processing status of an uploaded document revision."""

    revision_id: uuid.UUID
    document_id: uuid.UUID
    document_code: str
    revision_number: int
    processing_status: str
    error_message: str | None = None


class DocumentLibraryItem(BaseModel):
    """One document with its latest revision information."""

    document_id: uuid.UUID
    document_code: str
    title: str | None
    original_filename: str
    revision_id: uuid.UUID
    revision_number: int
    processing_status: str
    error_message: str | None = None
    file_size_bytes: int
    created_at: datetime


class DocumentLibraryResponse(BaseModel):
    """Documents available under the selected Type."""

    type_id: uuid.UUID
    documents: list[DocumentLibraryItem]


@router.get(
    "/by-type/{type_id}",
    response_model=DocumentLibraryResponse,
)
async def get_documents_by_type(
    type_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List documents under a Type, showing only the latest revision.

    Access is restricted to the user's organization and,
    for department-level users, their assigned department.
    """

    # ---------------------------------------------------------
    # VALIDATE USER ROLE
    # ---------------------------------------------------------

    role_name = current_user.role.name

    if role_name not in (
        "super_admin",
        "department_admin",
        "department_user",
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view documents.",
        )

    # ---------------------------------------------------------
    # VALIDATE TYPE OWNERSHIP AND ACCESS
    # ---------------------------------------------------------

    type_statement = (
        select(Type)
        .join(Department, Type.department_id == Department.id)
        .where(
            Type.id == type_id,
            Department.organization_id == current_user.organization_id,
            Type.is_active.is_(True),
            Department.is_active.is_(True),
        )
    )

    if role_name in ("department_admin", "department_user"):
        if current_user.department_id is None:
            raise HTTPException(
                status_code=403,
                detail="Your account is not assigned to a department.",
            )

        type_statement = type_statement.where(
            Department.id == current_user.department_id
        )

    type_record = await db.scalar(type_statement)

    if type_record is None:
        raise HTTPException(
            status_code=403,
            detail="The selected Type is unavailable or you do not have access.",
        )

    # ---------------------------------------------------------
    # IDENTIFY THE LATEST REVISION OF EACH DOCUMENT
    # ---------------------------------------------------------

    latest_revisions = (
        select(
            DocumentRevision.document_id,
            func.max(
                DocumentRevision.revision_number
            ).label("latest_revision_number"),
        )
        .group_by(DocumentRevision.document_id)
        .subquery()
    )

    # ---------------------------------------------------------
    # RETRIEVE DOCUMENTS WITH THEIR LATEST REVISIONS
    # ---------------------------------------------------------

    statement = (
        select(Document, DocumentRevision)
        .join(
            Type,
            Document.type_id == Type.id,
        )
        .join(
            Department,
            Type.department_id == Department.id,
        )
        .join(
            latest_revisions,
            Document.id == latest_revisions.c.document_id,
        )
        .join(
            DocumentRevision,
            (
                DocumentRevision.document_id == Document.id
            )
            & (
                DocumentRevision.revision_number
                == latest_revisions.c.latest_revision_number
            ),
        )
        .where(
            Type.id == type_id,
            Department.organization_id == current_user.organization_id,
            Document.is_active.is_(True),
        )
        .order_by(
            Document.title,
            Document.original_filename,
        )
    )

    if role_name in ("department_admin", "department_user"):
        statement = statement.where(
            Department.id == current_user.department_id
        )

    result = await db.execute(statement)
    records = result.all()

    # ---------------------------------------------------------
    # BUILD LIBRARY RESPONSE
    # ---------------------------------------------------------

    documents = [
        DocumentLibraryItem(
            document_id=document.id,
            document_code=document.code,
            title=document.title,
            original_filename=document.original_filename,
            revision_id=revision.id,
            revision_number=revision.revision_number,
            processing_status=revision.processing_status,
            error_message=revision.error_message,
            file_size_bytes=revision.file_size_bytes,
            created_at=revision.created_at,
        )
        for document, revision in records
    ]

    return DocumentLibraryResponse(
        type_id=type_id,
        documents=documents,
    )


@router.get(
    "/{revision_id}/status",
    response_model=DocumentStatusResponse,
)
async def get_document_status(
    revision_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve the latest processing status of a document revision.

    Access is restricted to the user's organization and,
    for department-level users, their assigned department.
    """

    role_name = current_user.role.name

    if role_name not in (
        "super_admin",
        "department_admin",
        "department_user",
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view document status.",
        )

    statement = (
        select(DocumentRevision, Document)
        .join(
            Document,
            DocumentRevision.document_id == Document.id,
        )
        .join(
            Type,
            Document.type_id == Type.id,
        )
        .join(
            Department,
            Type.department_id == Department.id,
        )
        .where(
            DocumentRevision.id == revision_id,
            Department.organization_id == current_user.organization_id,
        )
    )

    if role_name in ("department_admin", "department_user"):
        if current_user.department_id is None:
            raise HTTPException(
                status_code=403,
                detail="Your account is not assigned to a department.",
            )

        statement = statement.where(
            Department.id == current_user.department_id
        )

    result = await db.execute(statement)
    record = result.first()

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Document revision not found.",
        )

    revision, document = record

    return DocumentStatusResponse(
        revision_id=revision.id,
        document_id=document.id,
        document_code=document.code,
        revision_number=revision.revision_number,
        processing_status=revision.processing_status,
        error_message=revision.error_message,
    )


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=202,
)
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    type_id: uuid.UUID = Form(...),
    title: str | None = Form(default=None),
    existing_document_id: uuid.UUID | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a PDF and register it as a new document or revision.

    Processing is scheduled through the shared DocumentWorker.
    """

    # ---------------------------------------------------------
    # CHECK WORKER AVAILABILITY
    # ---------------------------------------------------------

    document_worker = getattr(
        request.app.state,
        "document_worker",
        None,
    )

    if document_worker is None:
        raise HTTPException(
            status_code=503,
            detail="Document processing service is unavailable.",
        )

    # ---------------------------------------------------------
    # VALIDATE USER ROLE
    # ---------------------------------------------------------

    role_name = current_user.role.name

    if role_name not in (
        "super_admin",
        "department_admin"
        
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to upload documents.",
        )

    # ---------------------------------------------------------
    # VALIDATE TYPE OWNERSHIP AND ACCESS
    # ---------------------------------------------------------

    type_statement = (
        select(Type)
        .join(Department, Type.department_id == Department.id)
        .where(
            Type.id == type_id,
            Department.organization_id == current_user.organization_id,
            Type.is_active.is_(True),
            Department.is_active.is_(True),
        )
    )

    if role_name in ("department_admin", "department_user"):
        if current_user.department_id is None:
            raise HTTPException(
                status_code=403,
                detail="Your account is not assigned to a department.",
            )

        type_statement = type_statement.where(
            Department.id == current_user.department_id
        )

    type_record = await db.scalar(type_statement)

    if type_record is None:
        raise HTTPException(
            status_code=403,
            detail="The selected Type is unavailable or you do not have access.",
        )

    # ---------------------------------------------------------
    # SAVE TEMPORARY UPLOAD AND VALIDATE FILE SIZE
    # ---------------------------------------------------------

    document_service = DocumentService()
    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=".pdf",
            delete=False,
        ) as temporary_file:

            temporary_path = Path(temporary_file.name)
            total_size = 0

            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > document_service.max_upload_size_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail="Uploaded file exceeds the maximum allowed size.",
                    )

                temporary_file.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF is empty.",
            )

        # Check that the file contains a PDF header.
        with temporary_path.open("rb") as uploaded_file:
            header = uploaded_file.read(1024)

        if b"%PDF-" not in header:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF.",
            )

        # -----------------------------------------------------
        # REGISTER DOCUMENT OR CREATE A REVISION
        # -----------------------------------------------------

        registration = await document_service.register_document(
            session=db,
            file_path=temporary_path,
            type_id=type_id,
            title=title,
            original_filename=file.filename,
            created_by_user_id=current_user.id,
            existing_document_id=existing_document_id,
        )

        # Load database-generated values for the response.
        await db.refresh(registration.document)
        await db.refresh(registration.revision)

        # -----------------------------------------------------
        # SCHEDULE BACKGROUND PROCESSING
        # -----------------------------------------------------

        if registration.revision.processing_status in (
            "pending",
            "failed",
        ):
            background_tasks.add_task(
                document_worker.process_revision,
                registration.revision.id,
            )

        return DocumentUploadResponse(
            document_id=registration.document.id,
            document_code=registration.document.code,
            revision_id=registration.revision.id,
            revision_number=registration.revision.revision_number,
            processing_status=registration.revision.processing_status,
            document_created=registration.document_created,
            revision_created=registration.revision_created,
            duplicate_content=registration.duplicate_content,
            message=(
                "Document upload registered successfully."
                if registration.revision_created
                else "Existing document revision reused."
            ),
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()

        await file.close()
