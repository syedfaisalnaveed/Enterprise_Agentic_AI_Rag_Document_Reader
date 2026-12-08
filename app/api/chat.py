
"""
RAG chat API endpoint.

Purpose:
Expose the existing LangGraph retrieval-augmented generation
workflow through a protected FastAPI HTTP endpoint.

Responsibilities:
- Require an authenticated and active user.
- Accept and validate troubleshooting questions.
- Derive organization ownership from the authenticated user.
- Enforce department-level access restrictions.
- Validate ownership of Department, Type, Document, and Revision filters.
- Pass only authorized filters to LangGraph.
- Execute the synchronous graph without blocking the
  asynchronous FastAPI event loop.
- Convert the workflow result into a structured API response.
- Return only source references cited in the generated answer.

Architecture:
HTTP Request
    |
    v
JWT Authentication
    |
    v
Authenticated User
    |
    v
Ownership Validation
    |
    v
RAGQueryRequest
    |
    v
LangGraph Workflow
    |
    +---- Retrieval Service
    |
    +---- Answer Generator
    |
    v
Citation-validated answer
    |
    v
Cited source references
    |
    v
RAGQueryResponse

Important:
This module does not initialize or own the RAG services.
The application lifespan initializes the shared workflow
and stores it in app.state.rag_graph.

Organization filtering is derived from the authenticated
user's database record, not trusted from client input.
"""


import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.department import Department
from app.models.document import Document
from app.models.document_revision import DocumentRevision
from app.models.type import Type
from app.models.user import User
from app.schemas.rag import (
    RAGQueryRequest,
    RAGQueryResponse,
    RAGSourceResponse,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/chat",
    tags=["RAG Chat"],
)


@router.post(
    "/query",
    response_model=RAGQueryResponse,
    summary="Ask an industrial troubleshooting question",
    description=(
        "Search organization-specific technical documents "
        "and generate an evidence-grounded answer. "
        "Requires JWT bearer authentication."
    ),
)
async def query_documents(
    payload: RAGQueryRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RAGQueryResponse:
    """
    Execute the existing LangGraph RAG workflow.

    Processing:
    1. Authenticate the request and retrieve the active user.
    2. Derive organization ownership from the authenticated user.
    3. Determine the department scope allowed for the user's role.
    4. Validate ownership of all supplied document filters.
    5. Retrieve the shared graph from the application state.
    6. Prepare the graph input using authorized request data.
    7. Invoke the synchronous graph in a worker thread.
    8. Obtain the generated answer and its cited sources.
    9. Convert the result into API response schemas.

    Returns:
        RAGQueryResponse containing the answer and only the
        source references cited in that answer.

    Raises:
        HTTPException:
            403 when the requested department is outside the
            authenticated user's permitted department scope.

            404 when a supplied Type, Document, or Revision
            does not exist within the permitted ownership scope.

            503 when the RAG workflow is not initialized.

            500 when workflow execution or result processing fails.
    """

    organization_id = current_user.organization_id
    role_code = current_user.role.code

    # Determine the department scope permitted by the user's role.
    if role_code == "super_admin":
        effective_department_id = payload.department_id

    else:
        # Department-level users are always restricted to their
        # assigned department, even when no department filter
        # is supplied in the request.
        effective_department_id = current_user.department_id

        if (
            payload.department_id is not None
            and payload.department_id != current_user.department_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access this department.",
            )

    # Validate a supplied department filter.
    # This also checks organization ownership and active status.
    if effective_department_id is not None:
        department_result = await db.execute(
            select(Department.id).where(
                Department.id == effective_department_id,
                Department.organization_id == organization_id,
                Department.is_active.is_(True),
            )
        )

        if department_result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested resource was not found or is not accessible.",
            )

    # Validate Type ownership.
    # A Type must belong to an active department in the user's
    # organization and within the permitted department scope.
    if payload.type_id is not None:
        type_query = (
            select(Type.id)
            .join(
                Department,
                Type.department_id == Department.id,
            )
            .where(
                Type.id == payload.type_id,
                Type.is_active.is_(True),
                Department.organization_id == organization_id,
                Department.is_active.is_(True),
            )
        )

        if effective_department_id is not None:
            type_query = type_query.where(
                Type.department_id == effective_department_id
            )

        type_result = await db.execute(type_query)

        if type_result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested resource was not found or is not accessible.",
            )

    # Validate Document ownership.
    # Its Type and Department must belong to the authenticated
    # organization and permitted department.
    if payload.document_id is not None:
        document_query = (
            select(Document.id)
            .join(
                Type,
                Document.type_id == Type.id,
            )
            .join(
                Department,
                Type.department_id == Department.id,
            )
            .where(
                Document.id == payload.document_id,
                Document.is_active.is_(True),
                Type.is_active.is_(True),
                Department.organization_id == organization_id,
                Department.is_active.is_(True),
            )
        )

        if effective_department_id is not None:
            document_query = document_query.where(
                Type.department_id == effective_department_id
            )

        if payload.type_id is not None:
            document_query = document_query.where(
                Document.type_id == payload.type_id
            )

        document_result = await db.execute(document_query)

        if document_result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested resource was not found or is not accessible.",
            )

    # Validate Revision ownership.
    # A revision must belong to an active Document, whose Type
    # and Department must be within the permitted ownership scope.
    if payload.revision_id is not None:
        revision_query = (
            select(DocumentRevision.id)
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
                DocumentRevision.id == payload.revision_id,
                Document.is_active.is_(True),
                Type.is_active.is_(True),
                Department.organization_id == organization_id,
                Department.is_active.is_(True),
            )
        )

        if effective_department_id is not None:
            revision_query = revision_query.where(
                Type.department_id == effective_department_id
            )

        if payload.type_id is not None:
            revision_query = revision_query.where(
                Document.type_id == payload.type_id
            )

        if payload.document_id is not None:
            revision_query = revision_query.where(
                DocumentRevision.document_id == payload.document_id
            )

        revision_result = await db.execute(revision_query)

        if revision_result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested resource was not found or is not accessible.",
            )

    # Obtain the shared workflow initialized during application startup.
    rag_graph = getattr(
        request.app.state,
        "rag_graph",
        None,
    )

    if rag_graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The RAG question-answering service is not available.",
        )

    # Prepare graph input using only server-authorized identifiers.
    graph_input = {
        "query": payload.query.strip(),
        "organization_id": str(organization_id),
        "department_id": (
            str(effective_department_id)
            if effective_department_id
            else None
        ),
        "type_id": (
            str(payload.type_id)
            if payload.type_id
            else None
        ),
        "document_id": (
            str(payload.document_id)
            if payload.document_id
            else None
        ),
        "revision_id": (
            str(payload.revision_id)
            if payload.revision_id
            else None
        ),
        "limit": payload.limit,
    }

    try:
        # The current graph uses synchronous retrieval and LLM calls.
        # Run it in a worker thread so the event loop remains available.
        result = await run_in_threadpool(
            rag_graph.invoke,
            graph_input,
        )

        rag_answer = result.get("answer")

        if rag_answer is None:
            raise RuntimeError(
                "The RAG workflow did not return an answer."
            )

        # Read the actual workflow status.
        # Never assume that a missing status means successful completion.
        workflow_status = result.get("status")

        allowed_statuses = {
            "completed",
            "validation_failed",
            "no_evidence",
        }

        if workflow_status not in allowed_statuses:
            raise RuntimeError(
                "The RAG workflow returned an invalid or missing status."
            )

        # Return only sources referenced by the generated answer.
        # The cited_sources property is provided by RAGAnswer.
        cited_sources = rag_answer.cited_sources

        # Convert internal source references into API response schemas.
        sources = [
            RAGSourceResponse(
                reference_id=source.reference_id,
                display_name=source.display_name,
                source_filename=source.source_filename,
                page_number=source.page_number,
                document_id=source.document_id,
                revision_id=source.revision_id,
                chunk_id=source.chunk_id,
                retrieval_score=source.retrieval_score,
            )
            for source in cited_sources
        ]

        return RAGQueryResponse(
            question=rag_answer.question,
            answer=rag_answer.answer,
            sources=sources,
            model_name=rag_answer.model_name,
            status=workflow_status,
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "RAG question-answering workflow failed."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "The troubleshooting request could not be "
                "processed. Please try again."
            ),
        ) from None
