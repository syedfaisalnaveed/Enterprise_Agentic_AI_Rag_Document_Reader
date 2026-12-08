
"""
Qdrant vector storage service.

Responsibilities:
- Maintain a persistent local Qdrant collection.
- Store document chunk embeddings and their metadata.
- Retrieve semantically similar chunks.
- Enforce organization-level search filtering.

This module does not generate embeddings or extract documents.

"""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from app.core.config import settings
from app.services.embedding_service import EmbeddedChunk
from fastembed import TextEmbedding


DEFAULT_COLLECTION_NAME = "document_chunks"


@dataclass
class VectorSearchResult:
    """Represents a retrieved document chunk and its similarity score."""

    point_id: str
    score: float
    payload: dict

    @property
    def text(self) -> str:
        return self.payload.get("text", "")

    @property
    def document_id(self) -> str | None:
        return self.payload.get("document_id")

    @property
    def revision_id(self) -> str | None:
        return self.payload.get("revision_id")

    @property
    def page_number(self) -> int | None:
        return self.payload.get("page_number")


class VectorStore:
    """
    Manages document embeddings in persistent local Qdrant storage.

    Each stored point contains:
    - A deterministic Qdrant point ID.
    - A numerical embedding vector.
    - Document and revision identifiers.
    - Organization and department identifiers.
    - Original text and extraction provenance.
    """

    def __init__(
        self,
        collection_name: str = DEFAULT_COLLECTION_NAME,
        storage_path: str | Path | None = None,
    ) -> None:

        if not collection_name.strip():
            raise ValueError("Collection name cannot be empty.")

        self.collection_name = collection_name

        self.storage_path = Path(
            storage_path or settings.qdrant_storage_path
        ).resolve()

        self.storage_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.embedding_dimension = TextEmbedding.get_embedding_size(
            settings.embedding_model
        )

        # Open persistent local Qdrant storage.
        self.client = QdrantClient(
            path=str(self.storage_path)
        )

        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Create the collection if it does not already exist."""

        if not self.client.collection_exists(
            collection_name=self.collection_name
        ):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=self.embedding_dimension,
                    distance=models.Distance.COSINE,
                ),
            )
            return

        collection = self.client.get_collection(
            collection_name=self.collection_name
        )

        existing_dimension = (
            collection.config.params.vectors.size
        )

        if existing_dimension != self.embedding_dimension:
            raise ValueError(
                "Existing Qdrant collection has an incompatible "
                f"vector dimension. Expected "
                f"{self.embedding_dimension}, "
                f"found {existing_dimension}."
            )

    @staticmethod
    def _generate_point_id(
        chunk_id: str,
        organization_id: str,
        document_id: str,
        revision_id: str,
    ) -> str:
        """Generate a tenant- and revision-specific point ID."""

        identity = (
            f"{organization_id}|"
            f"{document_id}|"
            f"{revision_id}|"
            f"{chunk_id}"
        )

        return str(
            uuid5(
                NAMESPACE_URL,
                f"enterprise-agentic-ai:{identity}",
            )
        )

    def _validate_vector(
        self,
        vector: list[float],
    ) -> None:
        """Validate vector dimensions and numerical values."""

        if len(vector) != self.embedding_dimension:
            raise ValueError(
                f"Expected {self.embedding_dimension} vector values; "
                f"received {len(vector)}."
            )

        if not all(isfinite(value) for value in vector):
            raise ValueError(
                "Vector contains invalid numerical values."
            )

    def upsert_embeddings(
        self,
        embedded_chunks: list[EmbeddedChunk],
        *,
        organization_id: str,
        department_id: str | None = None,
        type_id: str | None = None,
        batch_size: int = 64,
    ) -> int:
        """
        Store document embeddings in Qdrant.

        Organization ID is mandatory to preserve tenant ownership.

        Returns:
            Number of successfully submitted points.
        """

        if not organization_id or not organization_id.strip():
            raise ValueError("Organization ID is required.")

        if batch_size <= 0:
            raise ValueError("Batch size must be greater than zero.")

        if not embedded_chunks:
            return 0

        points = []

        for item in embedded_chunks:
            self._validate_vector(item.vector)

            chunk = item.chunk
            if not chunk.document_id or not chunk.revision_id:
                raise ValueError(
                    "Every chunk must have a document ID "
                    "and revision ID before vector storage."
                )

            payload = {
                "chunk_id": chunk.chunk_id,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "document_id": chunk.document_id,
                "revision_id": chunk.revision_id,
                "organization_id": organization_id,
                "department_id": department_id,
                "type_id": type_id,
                "page_number": chunk.page_number,
                "source_filename": chunk.source_filename,
                "source_path": chunk.source_path,
                "extraction_method": chunk.extraction_method,
                "ocr_confidence": chunk.ocr_confidence,
                "page_metadata": chunk.page_metadata or {},
            }

            points.append(
                models.PointStruct(
                    id=self._generate_point_id(
                        chunk_id=chunk.chunk_id,
                        organization_id=organization_id,
                        document_id=chunk.document_id,
                        revision_id=chunk.revision_id,
                    ),
                    vector=item.vector,
                    payload=payload,
                )
            )

        # Upload points in batches to control memory usage.
        for start in range(0, len(points), batch_size):
            batch = points[start:start + batch_size]

            self.client.upsert(
                collection_name=self.collection_name,
                points=batch,
                wait=True,
            )

        return len(points)

    def search(
        self,
        query_vector: list[float],
        *,
        organization_id: str,
        limit: int = 5,
        department_id: str | None = None,
        type_id: str | None = None,
        document_id: str | None = None,
        revision_id: str | None = None,
    ) -> list[VectorSearchResult]:
        """
        Retrieve the most relevant document chunks.

        Every search is restricted to the supplied organization.

        Optional filters can narrow the search by department,
        type, document, or specific document revision.
        """

        if not organization_id or not organization_id.strip():
            raise ValueError("Organization ID is required.")

        if limit <= 0:
            raise ValueError("Search limit must be greater than zero.")

        self._validate_vector(query_vector)

        conditions = [
            models.FieldCondition(
                key="organization_id",
                match=models.MatchValue(value=organization_id),
            )
        ]

        optional_filters = {
            "department_id": department_id,
            "type_id": type_id,
            "document_id": document_id,
            "revision_id": revision_id,
        }

        for field, value in optional_filters.items():
            if value is not None:
                conditions.append(
                    models.FieldCondition(
                        key=field,
                        match=models.MatchValue(value=value),
                    )
                )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=models.Filter(must=conditions),
            limit=limit,
            with_payload=True,
        )

        return [
            VectorSearchResult(
                point_id=str(point.id),
                score=point.score,
                payload=point.payload or {},
            )
            for point in response.points
        ]

    def count(self) -> int:
        """Return the number of stored points in the collection."""

        result = self.client.count(
            collection_name=self.collection_name,
            exact=True,
        )

        return result.count

    def close(self) -> None:
        """Close the Qdrant client and release local storage."""

        self.client.close()
