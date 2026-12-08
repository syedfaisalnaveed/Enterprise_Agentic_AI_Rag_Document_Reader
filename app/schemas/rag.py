
"""
RAG API schemas.

Purpose:
Define the request and response structures used by the
industrial troubleshooting question-answering API.

Responsibilities:
- Validate incoming troubleshooting questions.
- Validate optional document ownership filters as UUIDs.
- Define the source references returned with AI answers.
- Provide a consistent response structure for the frontend.

Architecture:
FastAPI Request
    |
    v
JWT Authentication
    |
    v
RAGQueryRequest
    |
    v
LangGraph Workflow
    |
    v
RAGQueryResponse

Important:
The organization_id is deliberately excluded from the
client request schema.

The authenticated user's organization ID is obtained from
the database through the JWT authentication dependency.
This ensures organization filtering is controlled by the
server rather than trusted from client input.

UUIDs are used for internal database identifiers.
Human-readable document codes can be added to source responses
when the document metadata is made available to the retrieval layer.
"""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RAGQueryRequest(BaseModel):
    """
    Validate a troubleshooting question submitted to the API.

    Fields:
        query:
            The user's troubleshooting question.

        department_id:
            Optional UUID filter for a specific department.

        type_id:
            Optional UUID filter for a document-bearing entity.

        document_id:
            Optional UUID filter for a specific logical document.

        revision_id:
            Optional UUID filter for a specific document revision.

        limit:
            Maximum number of document chunks to retrieve.

    Organization ownership is derived from the authenticated
    user's database record, not from the request body.
    """

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        min_length=3,
        max_length=2000,
        description="Industrial troubleshooting question",
    )

    department_id: UUID | None = Field(
        default=None,
        description="Optional department filter",
    )

    type_id: UUID | None = Field(
        default=None,
        description="Optional document-bearing entity filter",
    )

    document_id: UUID | None = Field(
        default=None,
        description="Optional logical document filter",
    )

    revision_id: UUID | None = Field(
        default=None,
        description="Optional document revision filter",
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of retrieved document chunks",
    )


class RAGSourceResponse(BaseModel):
    """
    Represent an individual document source supporting an answer.

    Each source identifies the retrieved chunk and its original
    document location so users can trace the AI answer to evidence.

    Only sources actually cited in the generated answer should
    be included in the final API response.
    """

    model_config = ConfigDict(from_attributes=True)

    reference_id: str
    display_name: str
    source_filename: str
    page_number: int | None = None
    document_id: str | None = None
    revision_id: str | None = None
    chunk_id: str | None = None
    retrieval_score: float


class RAGQueryResponse(BaseModel):
    """
    Define the complete response returned by the RAG API.

    Status values:
    - completed: Answer passed citation validation.
    - validation_failed: Citation validation failed.
    - no_evidence: No usable evidence was retrieved.
    """

    model_config = ConfigDict(from_attributes=True)

    question: str
    answer: str
    sources: list[RAGSourceResponse] = Field(default_factory=list)
    model_name: str
    status: Literal[
        "completed",
        "validation_failed",
        "no_evidence",
    ]
