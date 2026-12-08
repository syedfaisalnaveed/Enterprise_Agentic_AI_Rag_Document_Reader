
"""
Document retrieval service.

Responsibilities:
- Accept natural-language search questions.
- Generate query embeddings through EmbeddingService.
- Search Qdrant through VectorStore.
- Apply organization-level and optional metadata filters.
- Return structured document retrieval results.

This module coordinates embedding generation and vector search.
It does not extract documents, generate document embeddings,
or modify database records.
"""

from dataclasses import dataclass

from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorSearchResult, VectorStore


@dataclass
class RetrievalResponse:
    """Represents the results returned by a document retrieval operation."""

    query: str
    results: list[VectorSearchResult]

    @property
    def total_results(self) -> int:
        """Return the number of retrieved chunks."""

        return len(self.results)

    @property
    def has_results(self) -> bool:
        """Indicate whether any relevant chunks were retrieved."""

        return bool(self.results)


class RetrievalService:
    """
    Coordinates query embedding generation and Qdrant search.

    EmbeddingService converts the user's question into a vector.
    VectorStore searches for semantically similar document chunks.

    Organization ID is mandatory to enforce organization-level
    data isolation during every retrieval operation.
    """

    def __init__(
        self,
        embedding_service: EmbeddingService | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:

        self.embedding_service = (
            embedding_service or EmbeddingService()
        )

        self.vector_store = (
            vector_store or VectorStore()
        )

    def retrieve(
        self,
        query: str,
        *,
        organization_id: str,
        limit: int = 5,
        department_id: str | None = None,
        type_id: str | None = None,
        document_id: str | None = None,
        revision_id: str | None = None,
    ) -> RetrievalResponse:
        """
        Retrieve relevant document chunks for a user's question.

        Args:
            query: Natural-language search question.
            organization_id: Mandatory organization identifier.
            limit: Maximum number of chunks to retrieve.
            department_id: Optional department filter.
            type_id: Optional document type filter.
            document_id: Optional document filter.
            revision_id: Optional document revision filter.

        Returns:
            RetrievalResponse containing the original query
            and matching document chunks.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if not organization_id or not organization_id.strip():
            raise ValueError("Organization ID is required.")

        if limit <= 0:
            raise ValueError(
                "Search limit must be greater than zero."
            )

        normalized_query = query.strip()

        # Step 1: Convert the user's question into an embedding vector.
        query_vector = self.embedding_service.embed_query(
            normalized_query
        )

        # Step 2: Search Qdrant using the query vector and metadata filters.
        search_results = self.vector_store.search(
            query_vector,
            organization_id=organization_id,
            limit=limit,
            department_id=department_id,
            type_id=type_id,
            document_id=document_id,
            revision_id=revision_id,
        )

        # Step 3: Return the query and retrieved document chunks.
        return RetrievalResponse(
            query=normalized_query,
            results=search_results,
        )

    def close(self) -> None:
        """Close the vector store and release its resources."""

        self.vector_store.close()
