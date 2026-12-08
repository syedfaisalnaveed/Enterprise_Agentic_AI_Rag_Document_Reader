"""
The chunker will convert extracted PDF pages into smaller, retrieval-ready text sections while preserving their source information.

Purpose of this file:
- Convert extracted PDF pages into retrieval-ready text chunks.
- Preserve original page numbers and extraction methods.
- Retain OCR confidence and page metadata.
- Generate deterministic chunk IDs.
- Support configurable chunk size and overlap.
- Keep the implementation independent of databases, embeddings and Qdrant.

"""


"""
Page-aware text chunking for extracted documents.

Responsibilities:
- Split extracted page text into retrieval-ready chunks.
- Preserve page-level extraction provenance.
- Support configurable chunk size and overlap.
- Generate deterministic chunk identifiers.

This module does not interact with databases, embedding models,
vector stores, or document storage.
"""

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from app.ingestion.extractor import ExtractedDocument


@dataclass
class TextChunk:
    """Represents a retrieval-ready section of an extracted document."""

    chunk_id: str
    chunk_index: int
    page_number: int
    text: str
    source_filename: str
    source_path: str
    extraction_method: str
    ocr_confidence: float | None
    document_id: str | None = None
    revision_id: str | None = None
    page_metadata: dict[str, Any] | None = None


class DocumentChunker:
    """
    Creates page-aware text chunks from extracted PDF content.

    Chunking uses character limits and attempts to preserve paragraph
    and sentence boundaries. Overlap provides context between chunks
    from the same page.
    """

    def __init__(
        self,
        chunk_size: int = 1200,
        chunk_overlap: int = 150,
    ) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero.")

        if chunk_overlap < 0:
            raise ValueError("chunk_overlap cannot be negative.")

        if chunk_overlap >= chunk_size:
            raise ValueError(
                "chunk_overlap must be smaller than chunk_size."
            )

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalize whitespace without removing paragraph boundaries."""

        text = text.replace("\r\n", "\n").replace("\r", "\n")

        paragraphs = []

        for paragraph in text.split("\n"):
            cleaned = re.sub(r"[ \t]+", " ", paragraph).strip()

            if cleaned:
                paragraphs.append(cleaned)
            elif paragraphs and paragraphs[-1] != "":
                paragraphs.append("")

        return "\n".join(paragraphs).strip()

    def _find_boundary(
        self,
        text: str,
        start: int,
        maximum_end: int,
    ) -> int:
        """
        Find a natural chunk boundary.

        Preference:
        1. Paragraph boundary.
        2. Sentence boundary.
        3. Word boundary.
        4. Hard character boundary.
        """

        minimum_end = start + int(self.chunk_size * 0.5)

        # Prefer paragraph boundaries when reasonably close.
        paragraph_boundary = text.rfind(
            "\n\n",
            start,
            maximum_end,
        )

        if paragraph_boundary >= minimum_end:
            return paragraph_boundary

        # Prefer sentence boundaries.
        sentence_matches = list(
            re.finditer(
                r'[.!?](?:["\')\]]*)\s+',
                text[start:maximum_end],
            )
        )

        if sentence_matches:
            boundary = start + sentence_matches[-1].end()

            if boundary >= minimum_end:
                return boundary

        # Fall back to a word boundary.
        word_boundary = text.rfind(
            " ",
            start,
            maximum_end,
        )

        if word_boundary > start:
            return word_boundary

        # No suitable natural boundary exists.
        return maximum_end

    def _split_text(self, text: str) -> list[str]:
        """Split normalized page text into overlapping chunks."""

        text = self._normalize_text(text)

        if not text:
            return []

        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        text_length = len(text)

        while start < text_length:
            maximum_end = min(
                start + self.chunk_size,
                text_length,
            )

            if maximum_end == text_length:
                end = text_length
            else:
                end = self._find_boundary(
                    text,
                    start,
                    maximum_end,
                )

            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= text_length:
                break

            # Move forward while retaining the configured overlap.
            next_start = max(
                start + 1,
                end - self.chunk_overlap,
            )

            # Skip whitespace at the beginning of the next chunk.
            while (
                next_start < text_length
                and text[next_start].isspace()
            ):
                next_start += 1

            # If overlap starts inside a word, advance to the next
            # word boundary. If there is no later whitespace, retain
            # the original position to avoid dropping unbroken text.
            if (
                0 < next_start < text_length
                and not text[next_start - 1].isspace()
                and not text[next_start].isspace()
            ):
                next_whitespace = re.search(
                    r"\s",
                    text[next_start:],
                )

                if next_whitespace:
                    next_start += next_whitespace.end()

            # Defensive protection against an infinite loop.
            if next_start <= start:
                next_start = end

            start = next_start

        return chunks

    @staticmethod
    def _generate_chunk_id(
        source_path: str,
        page_number: int,
        chunk_index: int,
        text: str,
    ) -> str:
        """Generate a deterministic identifier for a text chunk."""

        identity = (
            f"{source_path}|"
            f"{page_number}|"
            f"{chunk_index}|"
            f"{text}"
        )

        return hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _get_page_metadata(page: Any) -> dict[str, Any]:
        """Collect relevant page-level extraction metadata."""

        return {
            "width_points": page.width_points,
            "height_points": page.height_points,
            "embedded_image_count": page.embedded_image_count,
        }

    def chunk_document(
        self,
        document: ExtractedDocument,
        *,
        document_id: str | None = None,
        revision_id: str | None = None,
    ) -> list[TextChunk]:
        """
        Convert an extracted PDF document into text chunks.

        Each page is processed independently to preserve page-level
        source references.

        Args:
            document: Result returned by PDFExtractor.
            document_id: Optional logical document identifier.
            revision_id: Optional document revision identifier.

        Returns:
            Ordered list of TextChunk objects.
        """

        result: list[TextChunk] = []
        chunk_index = 0

        for page in document.pages:
            page_text = self._normalize_text(page.text)

            # Ignore pages without useful extracted text.
            if not page_text:
                continue

            page_chunks = self._split_text(page_text)

            for chunk_text in page_chunks:
                chunk_index += 1

                chunk_id = self._generate_chunk_id(
                    document.source_path,
                    page.page_number,
                    chunk_index,
                    chunk_text,
                )

                result.append(
                    TextChunk(
                        chunk_id=chunk_id,
                        chunk_index=chunk_index,
                        page_number=page.page_number,
                        text=chunk_text,
                        source_filename=document.filename,
                        source_path=document.source_path,
                        extraction_method=page.extraction_method,
                        ocr_confidence=page.ocr_confidence,
                        document_id=document_id,
                        revision_id=revision_id,
                        page_metadata=self._get_page_metadata(page),
                    )
                )

        return result


def chunk_document(
    document: ExtractedDocument,
    *,
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
    document_id: str | None = None,
    revision_id: str | None = None,
) -> list[TextChunk]:
    """
    Convenience function for chunking an extracted document.
    """

    chunker = DocumentChunker(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    return chunker.chunk_document(
        document,
        document_id=document_id,
        revision_id=revision_id,
    )

"""

**************************************************************

VERIFY THE CHUNKER BY USING FOLLOWING COMMAND ON COMMAND PROMPT

***************************************************************
It extracts the furnace manual, creates chunks, and checks page references, 
extraction provenance, chunk sizes and deterministic IDs.


@'
from pathlib import Path

from app.ingestion.extractor import extract_pdf
from app.ingestion.chunker import DocumentChunker

pdf_path = Path(
    "data/test_manuals/5-2. FURNACE INSTRUCTION MANUAL.PDF"
)

document = extract_pdf(pdf_path)

chunker = DocumentChunker(
    chunk_size=1200,
    chunk_overlap=150,
)

chunks = chunker.chunk_document(
    document,
    document_id="test-document-001",
    revision_id="test-revision-001",
)

print("========== CHUNKING RESULTS ==========")
print(f"Document: {document.filename}")
print(f"Original pages: {document.total_pages}")
print(f"Generated chunks: {len(chunks)}")

print("\n========== VALIDATION ==========")

print(
    "Maximum chunk size:",
    max((len(chunk.text) for chunk in chunks), default=0)
)

print(
    "Unique chunk IDs:",
    len({chunk.chunk_id for chunk in chunks}) == len(chunks)
)

print(
    "Valid page references:",
    all(1 <= chunk.page_number <= document.total_pages for chunk in chunks)
)

print(
    "OCR provenance preserved:",
    all(chunk.extraction_method == "ocr" for chunk in chunks)
)

print(
    "Document ID preserved:",
    all(chunk.document_id == "test-document-001" for chunk in chunks)
)

print(
    "Revision ID preserved:",
    all(chunk.revision_id == "test-revision-001" for chunk in chunks)
)

print("\n========== FIRST THREE CHUNKS ==========")

for chunk in chunks[:3]:
    print(f"\nChunk index: {chunk.chunk_index}")
    print(f"Page: {chunk.page_number}")
    print(f"Method: {chunk.extraction_method}")
    print(f"OCR confidence: {chunk.ocr_confidence}")
    print(f"Characters: {len(chunk.text)}")
    print(f"ID: {chunk.chunk_id[:20]}...")
    print(f"Text: {chunk.text[:250]}")

print("\n========== DETERMINISM TEST ==========")

second_run = chunker.chunk_document(
    document,
    document_id="test-document-001",
    revision_id="test-revision-001",
)

print(
    "Identical chunk IDs on repeated run:",
    [c.chunk_id for c in chunks] == [c.chunk_id for c in second_run]
)
'@ | python -

====================================================================

OUTPUT:
-------
========== CHUNKING RESULTS ==========
Document: 5-2. FURNACE INSTRUCTION MANUAL.PDF
Original pages: 45
Generated chunks: 71

========== VALIDATION ==========
Maximum chunk size: 1198
Unique chunk IDs: True
Valid page references: True
OCR provenance preserved: True
Document ID preserved: True
Revision ID preserved: True

========== FIRST THREE CHUNKS ==========

Chunk index: 1
Page: 1
Method: ocr
OCR confidence: 80.3
Characters: 574
ID: a2f66c0e6bd5a1c511d4...
Text: Atlas Honda Limited
LP FURNACE ‘|
(AULP-220)
INSTRUCTION MANUAL
LORCA CU PLT DBS Hl
Product No. : F-20338
Date of Manufacture : March,2016
TOUNETSU Co., Ltd
Kansai Office 660-0092
7-16 Tsurumachi, Amagasakishi, Hyogo-Pref.
TEL 81-6-6419-6411 FAX 81-6

Chunk index: 2
Page: 2
Method: ocr
OCR confidence: 68.95
Characters: 1168
ID: 146a6c118443e7df1095...
Text: Table of contents
Attention items of maintenance and inspection
1, Outline offurnace::++:::> 1 5. Preparation for operation: ++ °° 17
1-1. About the structure: +++ °* > 1 6. Heater Power Operate: +++: ° 19
1-2. About the temperature control: + 1 6-1.

Chunk index: 3
Page: 2
Method: ocr
OCR confidence: 68.95
Characters: 804
ID: 2ac4b5701238724607c0...
Text: lding furnace: 4 9-2. Stopper Automatic operation 28
3-1. Temperature rise (drying up) of 10. Emergency stop: +: ****'*> 29
furnaces: **** sees 4 11. Dealing Method With Abnormal: + 30
3-2. Supply of molten metal to Appendix 1: Meter of adjustment of

========== DETERMINISM TEST ==========
Identical chunk IDs on repeated run: True


"""