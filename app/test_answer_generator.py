
"""
Testing file for app/agents/answer_generator.py.

End-to-end test for RAG answer generation and citation validation.

This test verifies:
1. Retrieval from the actual furnace manual collection.
2. Organization, department, type, document and revision filtering.
3. Answer generation using the configured local Ollama model.
4. Source references containing actual manual filenames and pages.
5. Separation between retrieved evidence and generated answers.
6. Production citation validation.
7. Detection of unknown, combined, malformed and missing citations.
8. Successful citation validation before an answer is accepted.

This test does not modify database records or upload documents.

Note:
The citation validation tests run independently before the integration
test. The integration test requires the existing Qdrant collection and
a running Ollama service.
"""

from app.services.retrieval import RetrievalService
from app.agents.answer_generator import RAGAnswerGenerator


# Actual identifiers from the ten-manual ingestion process.
ORGANIZATION_ID = "c4042cc5-c7bb-4313-9b84-54c44d81cb63"
DEPARTMENT_ID = "ac9eef55-2a55-426d-b445-3e2b35ca5788"
TYPE_ID = "67d6cd0c-1c5a-4570-a14e-979c754eecf6"

# Furnace Instruction Manual.
DOCUMENT_ID = "cc3c1da4-0e49-4ff0-8627-d1b5a8d0ff77"
REVISION_ID = "fbb56e4e-e8ee-4fdc-9314-3d061652a5b2"


def run_citation_unit_tests() -> None:
    """
    Test the actual production citation validator.

    These checks do not require Qdrant, Ollama inference or a real document.
    """

    print("\n========== PRODUCTION CITATION VALIDATION TESTS ==========")

    test_cases = [
        {
            "name": "Valid individual citation",
            "answer": "The inspection is performed daily [S1].",
            "sources": ["S1"],
            "expected": True,
        },
        {
            "name": "Multiple individual citations",
            "answer": "Inspection is daily [S1]. Cleaning is weekly [S2].",
            "sources": ["S1", "S2"],
            "expected": True,
        },
        {
            "name": "Combined citations",
            "answer": "The inspection is documented [S1, S2].",
            "sources": ["S1", "S2"],
            "expected": False,
        },
        {
            "name": "Unknown source",
            "answer": "The inspection is documented [S99].",
            "sources": ["S1", "S2"],
            "expected": False,
        },
        {
            "name": "Missing citation",
            "answer": "The inspection is performed daily.",
            "sources": ["S1", "S2"],
            "expected": False,
        },
        {
            "name": "Malformed citation",
            "answer": "The inspection is documented [S 1].",
            "sources": ["S1"],
            "expected": False,
        },
        {
            "name": "Source identifier outside brackets",
            "answer": "The inspection is documented S1.",
            "sources": ["S1"],
            "expected": False,
        },
        {
            "name": "Valid citation followed by unknown citation",
            "answer": "The inspection is daily [S1]. It is also documented [S99].",
            "sources": ["S1", "S2"],
            "expected": False,
        },
    ]

    failed_tests = []

    for test_case in test_cases:
        result = RAGAnswerGenerator.validate_citations(
            answer=test_case["answer"],
            available_reference_ids=test_case["sources"],
        )

        passed = result.is_valid == test_case["expected"]

        print(
            f"{'PASS' if passed else 'FAIL'}: "
            f"{test_case['name']}"
        )

        if not passed:
            failed_tests.append(test_case["name"])
            print("  Expected:", test_case["expected"])
            print("  Actual:", result.is_valid)
            print("  Errors:", result.errors)

    if failed_tests:
        raise AssertionError(
            f"Citation unit tests failed: {failed_tests}"
        )

    print(
        f"\nAll {len(test_cases)} citation unit tests passed."
    )


def run_end_to_end_test() -> None:
    """
    Run retrieval and answer generation using actual project services.

    The test uses the existing furnace manual and verifies that the
    generated answer passes production citation validation.
    """

    retrieval_service = RetrievalService()

    try:
        print("\n========== RAG ANSWER GENERATION TEST ==========")

        # Step 1: Retrieve relevant passages from the actual manual.
        query = "What is the furnace operating temperature?"

        print("\n========== RETRIEVAL ==========")
        print("Question:", query)

        retrieval_response = retrieval_service.retrieve(
            query,
            organization_id=ORGANIZATION_ID,
            department_id=DEPARTMENT_ID,
            type_id=TYPE_ID,
            document_id=DOCUMENT_ID,
            revision_id=REVISION_ID,
            limit=5,
        )

        print(
            "Retrieved passages:",
            retrieval_response.total_results,
        )

        if not retrieval_response.has_results:
            raise RuntimeError(
                "No passages were retrieved from the selected "
                "furnace manual and revision."
            )

        # Verify all requested filters against actual retrieved results.
        for result in retrieval_response.results:

            if result.document_id != DOCUMENT_ID:
                raise AssertionError(
                    "A result belongs to an unexpected document."
                )

            if result.revision_id != REVISION_ID:
                raise AssertionError(
                    "A result belongs to an unexpected revision."
                )

            if (
                result.payload.get("organization_id")
                != ORGANIZATION_ID
            ):
                raise AssertionError(
                    "A result belongs to an unexpected organization."
                )

            if (
                result.payload.get("department_id")
                != DEPARTMENT_ID
            ):
                raise AssertionError(
                    "A result belongs to an unexpected department."
                )

            if (
                result.payload.get("type_id")
                != TYPE_ID
            ):
                raise AssertionError(
                    "A result belongs to an unexpected type."
                )

        print("Organization filter: PASSED")
        print("Department filter: PASSED")
        print("Type filter: PASSED")
        print("Document filter: PASSED")
        print("Revision filter: PASSED")

        # Step 2: Generate an answer using retrieved passages.
        print("\n========== ANSWER GENERATION ==========")

        answer_generator = RAGAnswerGenerator()

        rag_response = answer_generator.generate(
            retrieval_response
        )

        print("Model:", rag_response.model_name)

        print("\n========== GENERATED ANSWER ==========")
        print(rag_response.answer)

        # Step 3: Display all retrieved source references.
        print("\n========== RETRIEVED SOURCE REFERENCES ==========")

        if not rag_response.sources:
            raise AssertionError(
                "The generated response has no source references."
            )

        for source in rag_response.sources:
            print(
                f"\n[{source.reference_id}]"
                f"\nDocument: {source.source_filename}"
                f"\nPage: {source.page_number}"
                f"\nDocument ID: {source.document_id}"
                f"\nRevision ID: {source.revision_id}"
                f"\nChunk ID: {source.chunk_id}"
                f"\nRetrieval score: {source.retrieval_score!r}"
            )

        # Step 4: Verify the production validation result.
        print("\n========== ANSWER VALIDATION ==========")

        print(
            "Answer is not empty:",
            bool(rag_response.answer.strip()),
        )

        print(
            "Retrieved sources available:",
            rag_response.has_sources,
        )

        print(
            "Citation validation status:",
            rag_response.validation_status,
        )

        if rag_response.validation_errors:
            print("Validation errors:")

            for error in rag_response.validation_errors:
                print("-", error)

        # Step 5: Verify source ownership and revision.
        print("\n========== SOURCE FILTER VERIFICATION ==========")

        document_filter_passed = all(
            source.document_id == DOCUMENT_ID
            for source in rag_response.sources
        )

        revision_filter_passed = all(
            source.revision_id == REVISION_ID
            for source in rag_response.sources
        )

        print(
            "All sources belong to requested document:",
            document_filter_passed,
        )

        print(
            "All sources belong to requested revision:",
            revision_filter_passed,
        )

        # Step 6: Display only the sources actually cited in the answer.
        print("\n========== CITED SOURCES ==========")

        cited_sources = rag_response.cited_sources

        if not cited_sources:
            print("No sources were accepted as cited sources.")
        else:
            for source in cited_sources:
                print(
                    f"[{source.reference_id}] "
                    f"{source.display_name}"
                )

        print(
            "Cited reference IDs:",
            rag_response.cited_reference_ids,
        )

        # Step 7: Validate the generated answer independently again.
        available_reference_ids = [
            source.reference_id
            for source in rag_response.sources
        ]

        citation_result = RAGAnswerGenerator.validate_citations(
            answer=rag_response.answer,
            available_reference_ids=available_reference_ids,
        )

        print("\n========== INDEPENDENT CITATION CHECK ==========")

        print(
            "Citations valid:",
            citation_result.is_valid,
        )

        print(
            "Cited references:",
            citation_result.cited_reference_ids,
        )

        if citation_result.errors:
            print("Citation errors:")

            for error in citation_result.errors:
                print("-", error)

        # Step 8: Evaluate all required integration checks.
        required_checks = {
            "Non-empty answer": bool(rag_response.answer.strip()),
            "Retrieved sources available": rag_response.has_sources,
            "Organization filtering": all(
                result.payload.get("organization_id")
                == ORGANIZATION_ID
                for result in retrieval_response.results
            ),
            "Department filtering": all(
                result.payload.get("department_id")
                == DEPARTMENT_ID
                for result in retrieval_response.results
            ),
            "Type filtering": all(
                result.payload.get("type_id")
                == TYPE_ID
                for result in retrieval_response.results
            ),
            "Document filtering": document_filter_passed,
            "Revision filtering": revision_filter_passed,
            "Production validation passed": (
                rag_response.validation_status == "passed"
            ),
            "Independent citation validation": (
                citation_result.is_valid
            ),
            "Cited sources identified": bool(cited_sources),
            "Cited source IDs match validation": (
                rag_response.cited_reference_ids
                == citation_result.cited_reference_ids
            ),
        }

        print("\n========== FINAL TEST RESULTS ==========")

        for check_name, passed in required_checks.items():
            print(
                f"{check_name}:",
                "PASSED" if passed else "FAILED",
            )

        failed_checks = [
            name
            for name, passed in required_checks.items()
            if not passed
        ]

        if failed_checks:
            raise AssertionError(
                "Integration test failed: "
                + ", ".join(failed_checks)
            )

        print("\nALL END-TO-END TEST CHECKS PASSED.")

    finally:
        retrieval_service.close()


def main() -> None:
    """Run citation unit tests followed by the end-to-end integration test."""

    run_citation_unit_tests()
    run_end_to_end_test()


if __name__ == "__main__":
    main()
