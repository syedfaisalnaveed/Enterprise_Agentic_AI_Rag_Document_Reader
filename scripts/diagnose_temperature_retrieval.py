
"""
Diagnostic: Inspect furnace temperature retrieval results.

This script investigates why the furnace temperature question
may retrieve unrelated document passages.

It does not modify documents, embeddings, or Qdrant records.
"""

import sys
from pathlib import Path

# Add the project root so Python can import the app package.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.retrieval import RetrievalService


COLLECTION_NAME = "document_chunks_v2"

ORGANIZATION_ID = "test-organization-001"
DEPARTMENT_ID = "test-department-001"
TYPE_ID = "test-type-001"

#QUERY = "What is the recommended operating temperature for the furnace?"
QUERY = (
    "Before molten metal is put into the furnace, "
    "what temperature must the furnace atmosphere reach, "
    "and at what temperature should molten metal be introduced?"
)

RETRIEVAL_LIMIT = 10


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

        print("=" * 75)
        print("FURNACE TEMPERATURE RETRIEVAL DIAGNOSTIC")
        print("=" * 75)

        response = retrieval_service.retrieve(
            QUERY,
            organization_id=ORGANIZATION_ID,
            department_id=DEPARTMENT_ID,
            type_id=TYPE_ID,
            limit=RETRIEVAL_LIMIT,
        )

        print(f"\nQuestion: {response.query}")
        print(f"Total retrieved results: {response.total_results}")

        for index, item in enumerate(response.results, start=1):

            print("\n" + "=" * 75)
            print(f"RESULT {index}")
            print("=" * 75)

            print(f"Similarity score : {item.score:.6f}")
            print(f"Document ID      : {item.document_id}")
            print(f"Revision ID      : {item.revision_id}")
            print(f"Page number      : {item.page_number}")
            print(f"Chunk ID         : {item.payload.get('chunk_id')}")
            print(f"Chunk index      : {item.payload.get('chunk_index')}")
            print(f"Source filename  : {item.payload.get('source_filename')}")
            print(f"Extraction method: {item.payload.get('extraction_method')}")

            print("\nFULL RETRIEVED TEXT:")
            print("-" * 75)
            print(item.text)
            print("-" * 75)

        print("\nDIAGNOSTIC COMPLETED.")

    finally:
        retrieval_service.close()


if __name__ == "__main__":
    main()
