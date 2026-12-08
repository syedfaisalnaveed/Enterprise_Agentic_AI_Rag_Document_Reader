
"""
Embedding service for document ingestion and semantic retrieval.

Responsibilities:
- Load the configured FastEmbed model.
- Generate embeddings for document chunks.
- Generate embeddings for search queries.
- Preserve chunk metadata alongside generated vectors.
- Validate generated embedding dimensions.

This module does not communicate with Qdrant or persist vectors.

We use two different methods:
- passage_embed() for manual content and document chunks.
- query_embed() for user search questions.
This lets the embedding model apply its retrieval-specific processing appropriately

"""

from dataclasses import dataclass
from math import isfinite
from typing import Sequence

from fastembed import TextEmbedding

from app.core.config import settings
from app.ingestion.chunker import TextChunk


@dataclass
class EmbeddedChunk:
    """A text chunk paired with its numerical embedding vector."""

    chunk: TextChunk
    vector: list[float]

    @property
    def chunk_id(self) -> str:
        return self.chunk.chunk_id

    @property
    def page_number(self) -> int:
        return self.chunk.page_number

    @property
    def text(self) -> str:
        return self.chunk.text


class EmbeddingService:
    """
    Generates document and query embeddings using FastEmbed.

    Model initialization is lazy: the model is loaded only when
    the first embedding operation is requested.
    """

    def __init__(
        self,
        model_name: str | None = None,
        batch_size: int = 32,
    ) -> None:

        if batch_size <= 0:
            raise ValueError("batch_size must be greater than zero.")

        self.model_name = model_name or settings.embedding_model
        self.batch_size = batch_size

        self.embedding_dimension = TextEmbedding.get_embedding_size(
            self.model_name
        )

        self._model: TextEmbedding | None = None

    def _get_model(self) -> TextEmbedding:
        """Load the embedding model once and reuse it."""

        if self._model is None:
            self._model = TextEmbedding(
                model_name=self.model_name
            )

        return self._model

    def _validate_vector(
        self,
        vector: list[float],
    ) -> None:
        """Validate embedding dimensions and numerical values."""

        if len(vector) != self.embedding_dimension:
            raise ValueError(
                "Unexpected embedding dimension. "
                f"Expected {self.embedding_dimension}, "
                f"received {len(vector)}."
            )

        if not all(isfinite(value) for value in vector):
            raise ValueError(
                "Embedding contains invalid numerical values."
            )

    def embed_chunks(
        self,
        chunks: Sequence[TextChunk],
    ) -> list[EmbeddedChunk]:
        """
        Generate passage embeddings for document chunks.

        The original TextChunk object is retained alongside
        its generated vector.
        """

        if not chunks:
            return []

        texts = []

        for chunk in chunks:
            if not chunk.text.strip():
                raise ValueError(
                    f"Chunk {chunk.chunk_id} contains empty text."
                )

            texts.append(chunk.text)

        model = self._get_model()

        vectors = list(
            model.passage_embed(
                texts,
                batch_size=self.batch_size,
            )
        )

        if len(vectors) != len(chunks):
            raise RuntimeError(
                "Embedding count does not match chunk count. "
                f"Chunks: {len(chunks)}, "
                f"embeddings: {len(vectors)}."
            )

        results = []

        for chunk, vector in zip(chunks, vectors):
            vector_values = vector.tolist()

            self._validate_vector(vector_values)

            results.append(
                EmbeddedChunk(
                    chunk=chunk,
                    vector=vector_values,
                )
            )

        return results

    def embed_query(self, query: str) -> list[float]:
        """
        Generate an embedding for a semantic search query.

        Uses the model's query-specific embedding method.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        model = self._get_model()

        vectors = list(
            model.query_embed(query.strip())
        )

        if not vectors:
            raise RuntimeError(
                "The embedding model returned no query vector."
            )

        vector_values = vectors[0].tolist()

        self._validate_vector(vector_values)

        return vector_values
"""
************************************************

VERIFY EMBEDDING GENERATIONS

*************************************************

> @'
from pathlib import Path

from app.ingestion.pipeline import process_pdf
from app.services.embedding_service import EmbeddingService

pdf_path = Path(
    "data/test_manuals/5-2. FURNACE INSTRUCTION MANUAL.PDF"
)

print("Processing PDF...")

result = process_pdf(
    pdf_path,
    document_id="test-document-001",
    revision_id="test-revision-001",
)

print("Generated chunks:", result.total_chunks)

print("\nInitializing embedding service...")

embedding_service = EmbeddingService()

print("Model:", embedding_service.model_name)
print("Embedding dimensions:", embedding_service.embedding_dimension)

print("\nGenerating document embeddings...")

embedded_chunks = embedding_service.embed_chunks(
    result.chunks
)

print("Embedded chunks:", len(embedded_chunks))

print("\n========== VALIDATION ==========")

print(
    "Chunk count preserved:",
    len(embedded_chunks) == len(result.chunks)
)

print(
    "Correct vector dimensions:",
    all(
        len(item.vector) == embedding_service.embedding_dimension
        for item in embedded_chunks
    )
)

print(
    "Chunk IDs preserved:",
    all(
        item.chunk_id == result.chunks[index].chunk_id
        for index, item in enumerate(embedded_chunks)
    )
)

print(
    "Document IDs preserved:",
    all(
        item.chunk.document_id == "test-document-001"
        for item in embedded_chunks
    )
)

print("\nGenerating search query embedding...")

query_vector = embedding_service.embed_query(
    "What are the furnace maintenance and inspection procedures?"
)

print("Query vector dimensions:", len(query_vector))

print(
    "Query embedding valid:",
    len(query_vector) == embedding_service.embedding_dimension
)
'@ | python -


OUTPUT:
-------
Processing PDF...
Generated chunks: 71

Initializing embedding service...
Model: BAAI/bge-base-en-v1.5
Embedding dimensions: 768

Generating document embeddings...
Downloading bytes:                                                                                                                        |  0.00B            Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN to enable higher rate limits and faster downloads.B /  0.00B            
Fetching 5 files: 100%|█████████████████████████████████████████████████████████████████████████████████████████████████████████| 5/5 [00:57<00:00, 11.43s/it]
Download complete: ███████████████████████████████████████████████████████████████████████████████████████████████████████████████████████|  219MB, 3.01MB/s  Embedded chunks: 71plete: 100%|███████████████████████████████████████████████████████████████████████████████████████████████████|  219MB /  219MB, 4.61MB/s  

========== VALIDATION ==========
Chunk count preserved: True
Correct vector dimensions: True
Chunk IDs preserved: True
Document IDs preserved: True

Generating search query embedding...
Query vector dimensions: 768
Query embedding valid: True
Download complete: ███████████████████████████████████████████████████████████████████████████████████████████████████████████████████████|  219MB, 3.01MB/s  
Reconstruction complete: 100%|███████████████████████████████████████████████████████████████████████████████████████████████████|  219MB /  219MB, 4.61MB/s  



"""