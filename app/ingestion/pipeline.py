
"""
Document ingestion pipeline.

Coordinates PDF extraction and text chunking.

Responsibilities:
- Accept a PDF document path.
- Extract document content using PDFExtractor.
- Generate retrieval-ready chunks using DocumentChunker.
- Preserve document, revision, page, and extraction provenance.
- Return a structured ingestion result.

This module does not handle:
- Database persistence.
- Document revision creation.
- Embedding generation.
- Vector database indexing.
"""

from dataclasses import dataclass
from pathlib import Path

from app.ingestion.extractor import (
    ExtractedDocument,
    extract_pdf,
)
from app.ingestion.chunker import (
    DocumentChunker,
    TextChunk,
)


@dataclass
class IngestionResult:
    """Structured result produced by the ingestion pipeline."""

    extracted_document: ExtractedDocument
    chunks: list[TextChunk]

    @property
    def filename(self) -> str:
        return self.extracted_document.filename

    @property
    def source_path(self) -> str:
        return self.extracted_document.source_path

    @property
    def total_pages(self) -> int:
        return self.extracted_document.total_pages

    @property
    def total_chunks(self) -> int:
        return len(self.chunks)

    @property
    def native_text_pages(self) -> int:
        return sum(
            page.extraction_method == "native_text"
            for page in self.extracted_document.pages
        )

    @property
    def ocr_pages(self) -> int:
        return sum(
            page.extraction_method == "ocr"
            for page in self.extracted_document.pages
        )

    @property
    def pages_without_text(self) -> int:
        return len(self.extracted_document.pages_without_text)


class DocumentIngestionPipeline:
    """
    Coordinates extraction and chunking of PDF documents.

    The pipeline is deliberately independent of database and
    vector-store implementations.
    """

    def __init__(
        self,
        chunk_size: int = 1200,
        chunk_overlap: int = 150,
    ) -> None:
        self.chunker = DocumentChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    def process_pdf(
        self,
        file_path: str | Path,
        *,
        document_id: str | None = None,
        revision_id: str | None = None,
    ) -> IngestionResult:
        """
        Extract and chunk a PDF document.

        Args:
            file_path: Path to the source PDF.
            document_id: Optional logical document identifier.
            revision_id: Optional registered revision identifier.

        Returns:
            IngestionResult containing extracted content and chunks.
        """

        # Stage 1: Extract document content.
        extracted_document = extract_pdf(file_path)

        # Stage 2: Convert extracted pages into retrieval chunks.
        chunks = self.chunker.chunk_document(
            extracted_document,
            document_id=document_id,
            revision_id=revision_id,
        )

        # Stage 3: Return the complete processing result.
        return IngestionResult(
            extracted_document=extracted_document,
            chunks=chunks,
        )


def process_pdf(
    file_path: str | Path,
    *,
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
    document_id: str | None = None,
    revision_id: str | None = None,
) -> IngestionResult:
    """
    Convenience function for processing a PDF document.
    """

    pipeline = DocumentIngestionPipeline(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    return pipeline.process_pdf(
        file_path,
        document_id=document_id,
        revision_id=revision_id,
    )


