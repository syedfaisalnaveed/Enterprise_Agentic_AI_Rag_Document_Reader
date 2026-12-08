# Important design notes
1. Qdrant uses UUID-compatible point IDs. Our chunk IDs are SHA-256 hashes, so we convert them deterministically into UUIDs while retaining the original chunk ID in the payload.
2. organization_id is mandatory for both insertion and search. This is an initial tenant-isolation safeguard; authorization must still be enforced by the API before calling this service.
3. The collection is created automatically if it does not exist.
4. The service supports optional department, Type and document filters.

# Verify Qdrant storage and retrieval
This test will process the furnace manual, generate embeddings and save all 71 chunks into your local Qdrant database. It will then perform a semantic search.

Important: This creates actual persistent vector data in data/qdrant. It uses a test organization ID so that we can verify organization filtering.

RUN command at command prompt with one file path
--------------------------------------------------
@'
from pathlib import Path

from app.ingestion.pipeline import process_pdf
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore

pdf_path = Path(
    "data/test_manuals/5-2. FURNACE INSTRUCTION MANUAL.PDF"
)

organization_id = "test-organization-001"

print("========== DOCUMENT PROCESSING ==========")

result = process_pdf(
    pdf_path,
    document_id="test-document-001",
    revision_id="test-revision-001",
)

print("Pages:", result.total_pages)
print("Chunks:", result.total_chunks)

print("\n========== EMBEDDING GENERATION ==========")

embedding_service = EmbeddingService()

embedded_chunks = embedding_service.embed_chunks(
    result.chunks
)

print("Embedded chunks:", len(embedded_chunks))

print("\n========== QDRANT STORAGE ==========")

vector_store = VectorStore(
    collection_name="document_chunks_v2"
)

try:
    stored_count = vector_store.upsert_embeddings(
        embedded_chunks,
        organization_id=organization_id,
        department_id="test-department-001",
        type_id="test-type-001",
    )

    print("Stored points:", stored_count)
    print("Total collection points:", vector_store.count())

    print("\n========== SEMANTIC SEARCH ==========")

    query = (
        "What are the furnace maintenance and inspection procedures?"
    )

    query_vector = embedding_service.embed_query(query)

    search_results = vector_store.search(
        query_vector,
        organization_id=organization_id,
        limit=5,
    )

    print("Search results:", len(search_results))

    for index, item in enumerate(search_results, start=1):
        print(f"\nResult {index}")
        print("Score:", round(item.score, 4))
        print("Page:", item.page_number)
        print("Document:", item.document_id)
        print("Revision:", item.revision_id)
        print("Text:", item.text[:300])

    print("\n========== TENANT FILTER TEST ==========")

    other_organization_results = vector_store.search(
        query_vector,
        organization_id="different-organization-999",
        limit=5,
    )

    print(
        "Other organization results:",
        len(other_organization_results),
    )

finally:
    vector_store.close()
'@ | python -

--------------------------------------------------------
