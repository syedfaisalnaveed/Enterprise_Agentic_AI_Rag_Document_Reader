
"""
PDF document extraction and OCR engine.

Responsibilities:
- Extract native text from PDF pages.
- Detect pages with insufficient native text.
- Apply RapidOCR to scanned or image-based pages.
- Preserve page numbers and extraction provenance.
- Capture OCR confidence where available.
- Extract document metadata and page information.
- Validate input files and report processing errors.

This module does not upload files, modify the database,
create embeddings, or communicate with Qdrant.

Diagram interpretation, advanced table extraction and
visual document understanding belong to later processing stages.
===================================================================================
What has improved compared with extractor_before_enhancement.py
-----------------------------------------------------------------------------------
The revised extractor provides:
- Native text extraction with RapidOCR fallback.
- PP-OCRv6 SMALL detection and recognition using ONNX Runtime.
- Lazy OCR model initialization.
- OCR confidence measurement, retained on a 0-100 scale.
- Better selection between native and OCR output.
- Page dimensions in PDF points.
- Embedded image counts for downstream visual processing.
- Average OCR confidence across processed pages.
- A list of pages with no extractable text.
- Specific errors for OCR initialization and processing failures.

It preserves the configured upload limit and the existing
ExtractedPage and ExtractedDocument data structures.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image
from rapidocr import RapidOCR

from app.core.config import settings


class DocumentExtractionError(Exception):
    """Raised when a document cannot be processed."""


class UnsupportedDocumentTypeError(DocumentExtractionError):
    """Raised when the supplied document format is unsupported."""


@dataclass(slots=True)
class ExtractedPage:
    """Structured content extracted from one PDF page."""

    page_number: int
    text: str
    extraction_method: str
    native_text: str = ""
    ocr_confidence: float | None = None
    width_points: float = 0.0
    height_points: float = 0.0
    embedded_image_count: int = 0


@dataclass(slots=True)
class ExtractedDocument:
    """Complete extraction result for a PDF document."""

    filename: str
    source_path: str
    file_size_bytes: int
    total_pages: int
    metadata: dict[str, Any] = field(default_factory=dict)
    pages: list[ExtractedPage] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        """Combine page content while retaining page boundaries."""

        return "\n\n".join(
            f"[Page {page.page_number}]\n{page.text}"
            for page in self.pages
            if page.text.strip()
        )

    @property
    def has_extractable_text(self) -> bool:
        """Return whether any page contains extracted text."""

        return any(page.text.strip() for page in self.pages)

    @property
    def ocr_pages(self) -> list[int]:
        """Return pages whose final extraction method was OCR."""

        return [
            page.page_number
            for page in self.pages
            if page.extraction_method == "ocr"
        ]

    @property
    def pages_without_text(self) -> list[int]:
        """Return pages where neither extraction method found text."""

        return [
            page.page_number
            for page in self.pages
            if not page.text.strip()
        ]

    @property
    def average_ocr_confidence(self) -> float | None:
        """Calculate average confidence across pages processed with OCR."""

        confidence_values = [
            page.ocr_confidence
            for page in self.pages
            if page.ocr_confidence is not None
        ]

        if not confidence_values:
            return None

        return round(
            sum(confidence_values) / len(confidence_values),
            2,
        )


class PDFExtractor:
    """
    Extract text and metadata from PDF documents.

    Processing strategy:

    1. Validate the PDF.
    2. Extract native text from each page.
    3. Detect pages with insufficient native text.
    4. Render those pages at the configured DPI.
    5. Run RapidOCR using PP-OCRv6 SMALL.
    6. Compare native and OCR results.
    7. Return structured page-level results.
    """

    def __init__(
        self,
        ocr_language: str = "eng",
        dpi: int = 300,
        min_native_text_chars: int = 40,
        ocr_timeout_seconds: int = 60,
    ) -> None:

        if not ocr_language.strip():
            raise ValueError("OCR language cannot be empty.")

        if not 72 <= dpi <= 600:
            raise ValueError("OCR DPI must be between 72 and 600.")

        if min_native_text_chars < 1:
            raise ValueError(
                "Minimum native text threshold must be positive."
            )

        if ocr_timeout_seconds < 1:
            raise ValueError(
                "OCR timeout must be at least one second."
            )

        self.ocr_language = ocr_language
        self.dpi = dpi
        self.min_native_text_chars = min_native_text_chars

        # Retained for compatibility with existing callers.
        # RapidOCR does not provide the same per-page timeout option.
        self.ocr_timeout_seconds = ocr_timeout_seconds

        # Load the OCR model only when OCR is first required.
        self._ocr_engine: RapidOCR | None = None

    # ---------------------------------------------------------
    # File validation
    # ---------------------------------------------------------

    @staticmethod
    def _validate_file(path: Path) -> int:
        """Validate the source PDF and return its file size."""

        if not path.exists():
            raise DocumentExtractionError(
                f"Document does not exist: {path}"
            )

        if not path.is_file():
            raise DocumentExtractionError(
                f"Expected a file, received: {path}"
            )

        if path.suffix.lower() != ".pdf":
            raise UnsupportedDocumentTypeError(
                "PDFExtractor supports PDF files only."
            )

        try:
            file_size = path.stat().st_size
        except OSError as exc:
            raise DocumentExtractionError(
                f"Unable to access document: {exc}"
            ) from exc

        if file_size == 0:
            raise DocumentExtractionError(
                "The PDF file is empty."
            )

        max_size = settings.max_upload_size_mb * 1024 * 1024

        if file_size > max_size:
            raise DocumentExtractionError(
                f"PDF exceeds the configured limit of "
                f"{settings.max_upload_size_mb} MB."
            )

        return file_size

    # ---------------------------------------------------------
    # Text processing
    # ---------------------------------------------------------

    @staticmethod
    def _clean_text(text: str) -> str:
        """Normalize extracted text without destroying line structure."""

        return (
            text.replace("\x00", "")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .strip()
        )

    @staticmethod
    def _useful_character_count(text: str) -> int:
        """Count non-whitespace characters in extracted text."""

        return sum(
            1 for character in text
            if not character.isspace()
        )

    def _requires_ocr(self, native_text: str) -> bool:
        """Determine whether native extraction is sufficient."""

        return (
            self._useful_character_count(native_text)
            < self.min_native_text_chars
        )

    # ---------------------------------------------------------
    # OCR engine initialization
    # ---------------------------------------------------------

    def _get_ocr_engine(self) -> RapidOCR:
        """
        Initialize and return the RapidOCR engine.

        The installed RapidOCR configuration selects:
        - Engine: ONNX Runtime
        - Detection: PP-OCRv6 SMALL
        - Recognition: PP-OCRv6 SMALL
        - Execution: CPU

        These settings match the successful SMALL benchmark.
        """

        if self._ocr_engine is None:
            try:
                self._ocr_engine = RapidOCR()

            except Exception as exc:
                raise DocumentExtractionError(
                    "Unable to initialize RapidOCR. "
                    f"Check the installed OCR models and dependencies: {exc}"
                ) from exc

        return self._ocr_engine

    # ---------------------------------------------------------
    # PDF page rendering
    # ---------------------------------------------------------

    def _render_page(self, page: pymupdf.Page) -> Image.Image:
        """Render a PDF page into an RGB PIL image."""

        scale = self.dpi / 72

        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale),
            colorspace=pymupdf.csRGB,
            alpha=False,
        )

        return Image.frombytes(
            "RGB",
            (pixmap.width, pixmap.height),
            pixmap.samples,
        )

    # ---------------------------------------------------------
    # OCR extraction
    # ---------------------------------------------------------

    def _extract_ocr(
        self,
        image: Image.Image,
        page_number: int,
    ) -> tuple[str, float | None]:
        """
        Extract OCR text and calculate average segment confidence.

        RapidOCR returns recognized text segments and confidence
        scores between 0 and 1. Confidence is converted to a
        0-100 scale to preserve the existing extractor convention.
        """

        try:
            ocr_engine = self._get_ocr_engine()

            # Use RGB input, matching the benchmark's image-based
            # RapidOCR processing rather than Tesseract preprocessing.
            image_array = np.asarray(
                image.convert("RGB")
            )

            result = ocr_engine(image_array)

            if result is None:
                return "", None

            texts = result.txts or []
            scores = result.scores or []

        except DocumentExtractionError:
            raise

        except Exception as exc:
            raise DocumentExtractionError(
                f"RapidOCR failed on PDF page {page_number}: {exc}"
            ) from exc

        # RapidOCR returns recognized text segments.
        ocr_text = "\n".join(
            str(text).strip()
            for text in texts
            if text and str(text).strip()
        )

        ocr_text = self._clean_text(ocr_text)

        confidence_values: list[float] = []

        for score in scores:
            try:
                confidence = float(score)

                if 0.0 <= confidence <= 1.0:
                    confidence_values.append(confidence * 100)

            except (TypeError, ValueError):
                continue

        average_confidence = None

        if confidence_values:
            average_confidence = round(
                sum(confidence_values) / len(confidence_values),
                2,
            )

        return ocr_text, average_confidence

    # ---------------------------------------------------------
    # Page extraction
    # ---------------------------------------------------------

    def _extract_page(
        self,
        page: pymupdf.Page,
        page_number: int,
    ) -> ExtractedPage:
        """Extract content and information from one PDF page."""

        # First attempt native PDF text extraction.
        native_text = self._clean_text(
            page.get_text(
                "text",
                sort=True,
            )
        )

        # Capture page information for downstream processing.
        width_points = round(page.rect.width, 2)
        height_points = round(page.rect.height, 2)

        embedded_image_count = len(
            page.get_images(full=True)
        )

        ocr_confidence = None

        # Use native extraction when sufficient text exists.
        if not self._requires_ocr(native_text):

            return ExtractedPage(
                page_number=page_number,
                text=native_text,
                extraction_method="native_text",
                native_text=native_text,
                width_points=width_points,
                height_points=height_points,
                embedded_image_count=embedded_image_count,
            )

        # Render and process pages requiring OCR.
        image = self._render_page(page)

        ocr_text, ocr_confidence = self._extract_ocr(
            image,
            page_number,
        )

        # Avoid discarding useful native text if OCR produces
        # less content or returns no recognized text.
        native_length = self._useful_character_count(
            native_text
        )

        ocr_length = self._useful_character_count(
            ocr_text
        )

        if ocr_length > native_length:

            final_text = ocr_text
            extraction_method = "ocr"

        else:

            final_text = native_text
            extraction_method = (
                "native_text" if native_text else "ocr"
            )

        return ExtractedPage(
            page_number=page_number,
            text=final_text,
            extraction_method=extraction_method,
            native_text=native_text,
            ocr_confidence=ocr_confidence,
            width_points=width_points,
            height_points=height_points,
            embedded_image_count=embedded_image_count,
        )

    # ---------------------------------------------------------
    # Document extraction
    # ---------------------------------------------------------

    def extract(
        self,
        file_path: str | Path,
    ) -> ExtractedDocument:
        """
        Extract a complete PDF document.

        Returns:
            ExtractedDocument with page-level text, metadata,
            OCR information and document properties.
        """

        path = Path(file_path)

        file_size = self._validate_file(path)

        extracted_pages: list[ExtractedPage] = []

        try:

            with pymupdf.open(path) as pdf:

                # Reject encrypted documents requiring a password.
                if pdf.needs_pass:
                    raise DocumentExtractionError(
                        "Password-protected PDFs are not supported."
                    )

                total_pages = pdf.page_count

                if total_pages == 0:
                    raise DocumentExtractionError(
                        "The PDF contains no pages."
                    )

                # Preserve available PDF metadata.
                raw_metadata = pdf.metadata or {}

                metadata = {
                    key: value
                    for key, value in raw_metadata.items()
                    if value
                }

                # Process each page independently.
                for page_index in range(total_pages):

                    page_number = page_index + 1

                    try:
                        page = pdf.load_page(page_index)

                        extracted_page = self._extract_page(
                            page,
                            page_number,
                        )

                        extracted_pages.append(
                            extracted_page
                        )

                    except DocumentExtractionError:
                        raise

                    except Exception as exc:
                        raise DocumentExtractionError(
                            f"Failed to extract PDF page "
                            f"{page_number}: {exc}"
                        ) from exc

                return ExtractedDocument(
                    filename=path.name,
                    source_path=str(path.resolve()),
                    file_size_bytes=file_size,
                    total_pages=total_pages,
                    metadata=metadata,
                    pages=extracted_pages,
                )

        except DocumentExtractionError:
            raise

        except Exception as exc:
            raise DocumentExtractionError(
                f"Failed to extract PDF '{path.name}': {exc}"
            ) from exc


# -------------------------------------------------------------
# Public convenience function
# -------------------------------------------------------------

def extract_pdf(
    file_path: str | Path,
) -> ExtractedDocument:
    """Convenience function for extracting a PDF document."""

    return PDFExtractor().extract(file_path)
