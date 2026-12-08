
"""
Purpose:
Process the ten test PDF manuals under one selected Type.

Responsibilities:
1. Discover the PDF files.
2. Register each PDF as a separate logical Document.
3. Maintain a manifest of document UUIDs to support safe reruns.
4. Create a new revision only when the PDF content changes.
5. Process pending or failed revisions through DocumentWorker.
6. Report individual results and a final batch summary.

Important:
- Does not identify documents by filename alone.
- Does not delete existing Qdrant vectors.
- Does not modify the original PDF files.
- Processes one document at a time.

It will use:
- data/test_manuals as the PDF source.
- TYP-101 as the destination Type.
- data/test_manuals_batch_manifest.json to remember document and revision UUIDs.
- Sequential processing, with individual error reporting.
- No deletion of existing Qdrant data.


"""

import asyncio
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.database.session import AsyncSessionLocal, engine
from app.models.document import Document
from app.models.document_revision import DocumentRevision
from app.models.type import Type
from app.services.document_service import DocumentService
from app.workers.document_worker import DocumentWorker


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_DIRECTORY = PROJECT_ROOT / "data" / "test_manuals"

MANIFEST_PATH = (
    PROJECT_ROOT
    / "data"
    / "test_manuals_batch_manifest.json"
)

TYPE_CODE = "TYP-101"

EXPECTED_PDF_COUNT = 10


# ---------------------------------------------------------
# Manifest management
# ---------------------------------------------------------

def load_manifest() -> dict:
    """
    Load the document UUID mapping from the batch manifest.

    The manifest allows the script to resume processing
    without creating duplicate logical documents.
    """

    if not MANIFEST_PATH.exists():
        return {
            "type_code": TYPE_CODE,
            "documents": {},
        }

    with MANIFEST_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:
        manifest = json.load(file)

    if manifest.get("type_code") != TYPE_CODE:
        raise ValueError(
            "The manifest belongs to a different Type."
        )

    if not isinstance(manifest.get("documents"), dict):
        raise ValueError(
            "The manifest has an invalid documents section."
        )

    return manifest


def save_manifest(manifest: dict) -> None:
    """
    Save the manifest atomically.

    A temporary file is written first and then replaces
    the previous manifest.
    """

    MANIFEST_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = MANIFEST_PATH.with_suffix(".tmp")

    with temporary_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            manifest,
            file,
            indent=4,
        )

    temporary_path.replace(MANIFEST_PATH)


# ---------------------------------------------------------
# PDF discovery
# ---------------------------------------------------------

def discover_pdfs() -> list[Path]:
    """
    Discover PDF files in the configured test directory.
    """

    if not PDF_DIRECTORY.exists():
        raise FileNotFoundError(
            f"PDF directory not found: {PDF_DIRECTORY}"
        )

    pdf_files = sorted(
        [
            path
            for path in PDF_DIRECTORY.iterdir()
            if path.is_file()
            and path.suffix.lower() == ".pdf"
        ],
        key=lambda path: path.name.lower(),
    )

    if len(pdf_files) != EXPECTED_PDF_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_PDF_COUNT} PDFs, "
            f"but found {len(pdf_files)}."
        )

    return pdf_files


# ---------------------------------------------------------
# Existing document lookup
# ---------------------------------------------------------

async def find_unmapped_existing_document(
    type_id: UUID,
    filename: str,
) -> Document | None:
    """
    Detect an existing document with the same original filename
    when no manifest mapping exists.

    This function deliberately does not assume that the filename
    identifies the document. It is only a safety check to prevent
    accidental duplicate registration after an interrupted run.
    """

    async with AsyncSessionLocal() as session:
        return await session.scalar(
            select(Document).where(
                Document.type_id == type_id,
                Document.original_filename == filename,
            )
        )


# ---------------------------------------------------------
# Document registration and processing
# ---------------------------------------------------------

async def process_one_pdf(
    pdf_path: Path,
    type_id: UUID,
    manifest: dict,
    worker: DocumentWorker,
    service: DocumentService,
) -> dict:
    """
    Register and process one PDF.

    Existing manifest entries identify the logical document
    through its UUID, not through its filename.
    """

    filename = pdf_path.name

    print("\n" + "=" * 70)
    print("PROCESSING:", filename)
    print("=" * 70)

    entry = manifest["documents"].get(filename)

    async with AsyncSessionLocal() as session:

        if entry is not None:
            # An existing manifest entry identifies the document.

            document_id = UUID(entry["document_id"])

            existing_document = await session.get(
                Document,
                document_id,
            )

            if existing_document is None:
                raise ValueError(
                    "Manifest document UUID does not exist: "
                    f"{document_id}"
                )

            if existing_document.type_id != type_id:
                raise ValueError(
                    "Manifest document belongs to another Type."
                )

            print("Existing document mapping found.")
            print("Document UUID:", document_id)

            # Check the uploaded content against the selected
            # logical document. Identical content creates no
            # additional revision; changed content creates one.

            registration = await service.register_document(
                session=session,
                file_path=pdf_path,
                type_id=type_id,
                original_filename=filename,
                existing_document_id=document_id,
            )

        else:
            # Do not silently associate an unmapped existing
            # document based on its filename.

            existing_document = await find_unmapped_existing_document(
                type_id,
                filename,
            )

            if existing_document is not None:
                raise ValueError(
                    "An existing document has this filename, "
                    "but no manifest mapping exists. "
                    "Manual reconciliation is required. "
                    f"Existing document UUID: {existing_document.id}"
                )

            print("Registering a new logical document.")

            registration = await service.register_document(
                session=session,
                file_path=pdf_path,
                type_id=type_id,
                title=pdf_path.stem,
                original_filename=filename,
            )

        document_id = registration.document.id
        revision_id = registration.revision.id

        # Persist the UUID mapping immediately after registration.
        # This supports resuming the batch after processing failures.

        manifest["documents"][filename] = {
            "document_id": str(document_id),
            "last_revision_id": str(revision_id),
            "original_filename": filename,
        }

        save_manifest(manifest)

        print("Document code:", registration.document.code)
        print("Document UUID:", document_id)
        print("Revision UUID:", revision_id)
        print(
            "Revision number:",
            registration.revision.revision_number,
        )
        print("Document created:", registration.document_created)
        print("Revision created:", registration.revision_created)
        print("Duplicate content:", registration.duplicate_content)

    # The registration session is now closed.
    # DocumentWorker manages its own database sessions.

    if registration.revision.processing_status == "completed":
        print("Processing skipped: revision is already completed.")

        return {
            "filename": filename,
            "document_code": registration.document.code,
            "revision_number": registration.revision.revision_number,
            "status": "completed",
            "pages": 0,
            "chunks": 0,
            "vectors": 0,
            "message": "Already completed; no reprocessing needed.",
        }

    print("\nStarting document worker...")

    result = await worker.process_revision(revision_id)

    # Refresh the manifest with the latest revision UUID.
    manifest["documents"][filename]["last_revision_id"] = (
        str(revision_id)
    )
    save_manifest(manifest)

    print("\nDOCUMENT RESULT")
    print("Status:", result.status)
    print("Pages:", result.total_pages)
    print("Chunks:", result.total_chunks)
    print("Vectors:", result.stored_vectors)
    print("Message:", result.message)

    return {
        "filename": filename,
        "document_code": registration.document.code,
        "revision_number": registration.revision.revision_number,
        "status": result.status,
        "pages": result.total_pages,
        "chunks": result.total_chunks,
        "vectors": result.stored_vectors,
        "message": result.message,
    }


# ---------------------------------------------------------
# Main batch workflow
# ---------------------------------------------------------

async def main() -> None:
    service = DocumentService()
    worker = DocumentWorker(service)

    results = []

    try:
        print("=" * 70)
        print("DOCUMENT BATCH PROCESSING")
        print("=" * 70)

        print("Project:", PROJECT_ROOT)
        print("PDF directory:", PDF_DIRECTORY)
        print("Manifest:", MANIFEST_PATH)
        print("Target Type:", TYPE_CODE)

        # Discover and validate the PDF files.

        pdf_files = discover_pdfs()

        print("\nPDF files discovered:", len(pdf_files))

        for index, pdf_path in enumerate(pdf_files, start=1):
            print(f"{index:02d}. {pdf_path.name}")

        # Load the manifest.

        manifest = load_manifest()

        # Resolve the destination Type.

        async with AsyncSessionLocal() as session:
            type_record = await session.scalar(
                select(Type).where(
                    Type.code == TYPE_CODE
                )
            )

            if type_record is None:
                raise ValueError(
                    f"Type {TYPE_CODE} was not found."
                )

            if not type_record.is_active:
                raise ValueError(
                    f"Type {TYPE_CODE} is inactive."
                )

            type_id = type_record.id

            print("\nDestination Type:")
            print(type_record.code, "|", type_record.name)
            print("Type UUID:", type_id)

        # Process PDFs sequentially.
        # Individual failures do not stop the remaining PDFs.

        for pdf_path in pdf_files:
            try:
                result = await process_one_pdf(
                    pdf_path=pdf_path,
                    type_id=type_id,
                    manifest=manifest,
                    worker=worker,
                    service=service,
                )

                results.append(result)

            except Exception as error:
                print("\nPROCESSING FAILED:", pdf_path.name)
                print("Error:", str(error))

                results.append({
                    "filename": pdf_path.name,
                    "document_code": "Not available",
                    "revision_number": "Not available",
                    "status": "failed",
                    "pages": 0,
                    "chunks": 0,
                    "vectors": 0,
                    "message": str(error),
                })

        # Final summary.

        print("\n" + "=" * 70)
        print("BATCH PROCESSING SUMMARY")
        print("=" * 70)

        print(
            f"{'DOCUMENT':45} {'STATUS':12} {'PAGES':7} "
            f"{'CHUNKS':8} {'VECTORS':8}"
        )

        print("-" * 85)

        for result in results:
            print(
                f"{result['filename'][:44]:45} "
                f"{result['status']:12} "
                f"{result['pages']:7} "
                f"{result['chunks']:8} "
                f"{result['vectors']:8}"
            )

        successful = sum(
            1 for result in results
            if result["status"] == "completed"
        )

        failed = sum(
            1 for result in results
            if result["status"] == "failed"
        )

        total_pages = sum(
            result["pages"] for result in results
        )

        total_chunks = sum(
            result["chunks"] for result in results
        )

        total_vectors = sum(
            result["vectors"] for result in results
        )

        print("\nTOTAL DOCUMENTS:", len(results))
        print("SUCCESSFUL:", successful)
        print("FAILED:", failed)
        print("TOTAL PAGES:", total_pages)
        print("TOTAL CHUNKS:", total_chunks)
        print("TOTAL VECTORS:", total_vectors)

        print("\nManifest saved at:")
        print(MANIFEST_PATH)

        if failed:
            print(
                "\nBATCH COMPLETED WITH FAILURES. "
                "Correct the reported issues and rerun the script."
            )
        else:
            print("\nALL DOCUMENTS PROCESSED SUCCESSFULLY.")

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

"""
***********************************************
RUN ABOVE SCRIPT FOR ALL 10 DOCUMENTS IN FOLDER
----------------------------------------------
> python -m scripts.process_test_manuals.py

OUTPUT:
-------
.... complete processing script
..............................
DOCUMENT RESULT
Status: completed
Pages: 191
Chunks: 204
Vectors: 204
Message: Document revision processed successfully.

======================================================================
BATCH PROCESSING SUMMARY
======================================================================
DOCUMENT                                      STATUS       PAGES   CHUNKS   VECTORS 
-------------------------------------------------------------------------------------
1. INSTRACTION MANUAL.PDF                     completed         16       18       18
2. OPERATION MANUAL.PDF                       completed         29       48       48
3. ASP SERVO SYSTEM INSTRUCTION MANUAL.PDF    completed         32       48       48
4. SERVO SYSTEM MANTENANCE MANUAL.PDF         completed         22       30       30
5-1. DRAWING.PDF                              completed         11       15       15
5-2. FURNACE INSTRUCTION MANUAL.PDF           completed         45       71       71
5-3. TRBPERATURE CONTROL PANEL DRAWING.PDF    completed         19       23       23
6. MAIN PARTS DRAWING.PDF                     completed         22       24       24
7-1. ELECTRIC CIRCUIT.PDF                     completed         43       46       46
7-2. SOFT.PDF                                 completed        191      204      204

TOTAL DOCUMENTS: 10
SUCCESSFUL: 10
FAILED: 0
TOTAL PAGES: 430
TOTAL CHUNKS: 527
TOTAL VECTORS: 527

Manifest saved at:
E:\Enterprise_Agentic_AI_Platform\data\test_manuals_batch_manifest.json

ALL DOCUMENTS PROCESSED SUCCESSFULLY.




"""