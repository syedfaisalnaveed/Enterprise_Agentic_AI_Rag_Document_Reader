
"""
Repeatable test for the RetrievalService.

This test verifies:
1. Natural-language query embedding.
2. Semantic document retrieval.
3. Organization-level filtering.
4. Department and type filtering.
5. Document and revision filtering.
6. Structured retrieval response.
"""

from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.retrieval import RetrievalService


COLLECTION_NAME = "document_chunks_v2"

ORGANIZATION_ID = "test-organization-001"
OTHER_ORGANIZATION_ID = "test-organization-002"

DEPARTMENT_ID = "test-department-001"
TYPE_ID = "test-type-001"

DOCUMENT_ID = "test-document-001"
REVISION_ID = "test-revision-001"


def main():

    embedding_service = EmbeddingService()

    vector_store = VectorStore(
        collection_name=COLLECTION_NAME
    )

    retrieval_service = RetrievalService(
        embedding_service=embedding_service,
        vector_store=vector_store,
    )

    try:

        print("========== RETRIEVAL SERVICE TEST ==========")

        query = (
            "How should the furnace be cleaned "
            "and maintained?"
        )

        response = retrieval_service.retrieve(
            query,
            organization_id=ORGANIZATION_ID,
            limit=5,
            department_id=DEPARTMENT_ID,
            type_id=TYPE_ID,
            document_id=DOCUMENT_ID,
            revision_id=REVISION_ID,
        )

        print("\n========== RETRIEVAL RESULTS ==========")

        print(f"Query: {response.query}")
        print(f"Total results: {response.total_results}")
        print(f"Has results: {response.has_results}")

        for index, item in enumerate(
            response.results,
            start=1,
        ):

            print(
                f"\nResult {index}"
                f"\nScore: {item.score:.4f}"
                f"\nDocument ID: {item.document_id}"
                f"\nRevision ID: {item.revision_id}"
                f"\nPage: {item.page_number}"
                f"\nText: {item.text[:300]}"
            )

        print("\n========== VALIDATION ==========")

        print(
            "Results belong to requested organization:",
            all(
                item.payload.get("organization_id")
                == ORGANIZATION_ID
                for item in response.results
            ),
        )

        print(
            "Results belong to requested document:",
            all(
                item.document_id == DOCUMENT_ID
                for item in response.results
            ),
        )

        print(
            "Results belong to requested revision:",
            all(
                item.revision_id == REVISION_ID
                for item in response.results
            ),
        )

        print(
            "Result count within requested limit:",
            response.total_results <= 5,
        )

        print("\n========== OTHER ORGANIZATION TEST ==========")

        other_response = retrieval_service.retrieve(
            query,
            organization_id=OTHER_ORGANIZATION_ID,
            limit=5,
        )

        print(
            "Other organization results:",
            other_response.total_results,
        )

        print(
            "Organization isolation:",
            not other_response.has_results,
        )

    finally:

        retrieval_service.close()


if __name__ == "__main__":
    main()
