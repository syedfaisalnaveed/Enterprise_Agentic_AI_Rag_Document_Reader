"""
This file will contain our repeatable test for document processing, embeddings, Qdrant storage, semantic search, 
and organization filtering.

# TEST

This test will:
1. Process the furnace instruction manual.
2. Generate embeddings for its chunks.
3. Store the embeddings in document_chunks_v2.
4. Run semantic search.
5. Verify that another organization's records are not returned.

"""


from pathlib import Path

from app.ingestion.pipeline import DocumentIngestionPipeline
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PDF_PATH = (
    PROJECT_ROOT
    / "data"
    / "test_manuals"
    / "5-2. FURNACE INSTRUCTION MANUAL.PDF"
)

ORGANIZATION_ID = "test-organization-001"
OTHER_ORGANIZATION_ID = "test-organization-002"
DOCUMENT_ID = "test-document-001"
REVISION_ID = "test-revision-001"


def main():
    vector_store = None

    try:
        print("========== DOCUMENT PROCESSING ==========")

        pipeline = DocumentIngestionPipeline()
        result = pipeline.process_pdf(
            PDF_PATH,
            document_id=DOCUMENT_ID,
            revision_id=REVISION_ID,
        )

        print(f"Pages: {result.total_pages}")
        print(f"Chunks: {result.total_chunks}")

        print("\n========== EMBEDDING GENERATION ==========")

        embedding_service = EmbeddingService()
        embedded_chunks = embedding_service.embed_chunks(
            result.chunks
        )

        print(f"Embedded chunks: {len(embedded_chunks)}")

        print("\n========== QDRANT STORAGE ==========")

        vector_store = VectorStore(
            collection_name="document_chunks_v2"
        )

        stored_count = vector_store.upsert_embeddings(
            embedded_chunks,
            organization_id=ORGANIZATION_ID,
            department_id="test-department-001",
            type_id="test-type-001",
        )

        print(f"Stored points: {stored_count}")
        print(f"Total collection points: {vector_store.count()}")

        print("\n========== SEMANTIC SEARCH ==========")

        query = "How should the furnace be cleaned and maintained?"

        query_vector = embedding_service.embed_query(query)

        search_results = vector_store.search(
            query_vector,
            organization_id=ORGANIZATION_ID,
            limit=5,
        )

        print(f"Search results: {len(search_results)}")

        for index, item in enumerate(search_results, start=1):
            print(
                f"\nResult {index}"
                f"\nScore: {item.score:.4f}"
                f"\nPage: {item.page_number}"
                f"\nText: {item.text[:250]}"
            )

        print("\n========== TENANT FILTER TEST ==========")

        other_results = vector_store.search(
            query_vector,
            organization_id=OTHER_ORGANIZATION_ID,
            limit=5,
        )

        print(
            f"Other organization results: "
            f"{len(other_results)}"
        )

    finally:
        if vector_store is not None:
            vector_store.close()


if __name__ == "__main__":
    main()

"""
*******************************************************************

Execute this file on command prompt
following result:

========== DOCUMENT PROCESSING ==========
Pages: 45
Chunks: 71

========== EMBEDDING GENERATION ==========
Embedded chunks: 71

========== QDRANT STORAGE ==========
Stored points: 71
Total collection points: 71

========== SEMANTIC SEARCH ==========
Search results: 5

Result 1
Score: 0.7339
Page: 2
Text: Table of contents
Attention items of maintenance and inspection
1, Outline offurnace::++:::> 1 5. Preparation for operation: ++ °° 17
1-1. About the structure: +++ °* > 1 6. Heater Power Operate: +++: ° 19
1-2. About the temperature control: + 1 6-1.

Result 2
Score: 0.7098
Page: 18
Text: 1 week)
Open the valve of bubbling pipe (or an iron pipe which is about 2m and with a
valve), insert it down until it reaches base of furnace.
Make sure no N2 gas scatters outside and then insert it into the full molten
metal to carry out babbling th

Result 3
Score: 0.6903
Page: 7
Text: Attention items of maintenance and inspection.
You must inspect usually to provide for troubles being caused by influence from
temperature, humidity, dust and vibration on the control panel or life of parts.
You must inspect and maintain in the contr

Result 4
Score: 0.6886
Page: 19
Text: of the molten metal from pressure chamber
to holding chamber.
To avoid this problem, please clean the furnace surely as mentioned above.
3X1. In the case of the backflow from pressure chamber to holding chamber occurs, the height of
the molten metal 

Result 5
Score: 0.6721
Page: 18
Text: ‘ please move the tools as like as sweeping the bottom.
é
3-3. Guidelines of removing oxide
A common phenomenon that aluminum oxidizes and oxide appears on holding
furnace.
It is very difficult to prevent from this phenomenon fundamentally. The struc

========== TENANT FILTER TEST ==========
Other organization results: 0


"""