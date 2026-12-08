
"""
This testing file tests the graph.py workflow.

The test uses the same Furnace manual, organization,
department, type, and revision used in the successful
RAG integration test.

The real Qwen model is used for answer generation.

The test distinguishes between:
1. Successful graph integration.
2. Successful citation validation of the generated answer.

A citation validation failure does not automatically
mean that the graph integration has failed.
"""


"""
LangGraph integration test.

Tests:
- Graph compilation and execution.
- Document retrieval through the graph.
- Organization and document/revision filtering.
- Answer generation through the graph.
- Source reference availability.
- Citation validation status propagation.
- Final workflow status consistency.
"""


from app.agents.answer_generator import RAGAnswerGenerator
from app.agents.graph import build_rag_graph
from app.services.retrieval import RetrievalService


# ---------------------------------------------------------
# TEST DATA
# ---------------------------------------------------------

ORGANIZATION_ID = "c4042cc5-c7bb-4313-9b84-54c44d81cb63"

DEPARTMENT_ID = "ac9eef55-2a55-426d-b445-3e2b35ca5788"

TYPE_ID = "67d6cd0c-1c5a-4570-a14e-979c754eecf6"

DOCUMENT_ID = "cc3c1da4-0e49-4ff0-8627-d1b5a8d0ff77"

REVISION_ID = "fbb56e4e-e8ee-4fdc-9314-3d061652a5b2"

QUESTION = (
    "What controls the furnace temperature, "
    "and how does the heating system regulate it?"
)


# ---------------------------------------------------------
# GRAPH INTEGRATION TEST
# ---------------------------------------------------------

def main() -> None:

    retrieval_service = RetrievalService()
    answer_generator = RAGAnswerGenerator()

    try:

        print("\n========== LANGGRAPH INTEGRATION TEST ==========")

        # Build the graph using the existing services.
        graph = build_rag_graph(
            retrieval_service=retrieval_service,
            answer_generator=answer_generator,
        )

        print("\nLangGraph workflow compiled successfully.")

        # Execute the workflow using the real Qwen model.
        result = graph.invoke(
            {
                "query": QUESTION,
                "organization_id": ORGANIZATION_ID,
                "department_id": DEPARTMENT_ID,
                "type_id": TYPE_ID,
                "document_id": DOCUMENT_ID,
                "revision_id": REVISION_ID,
                "limit": 5,
            }
        )

        retrieval = result.get("retrieval")
        answer = result.get("answer")
        workflow_status = result.get("status")

        print("\n========== WORKFLOW RESULTS ==========")

        print("Status:", workflow_status)

        if retrieval is None:
            raise AssertionError(
                "The workflow did not return retrieval results."
            )

        print("Retrieved passages:", retrieval.total_results)
        print("Evidence available:", retrieval.has_results)

        if answer is None:
            raise AssertionError(
                "The workflow did not return an answer."
            )

        print("\n========== GENERATED ANSWER ==========")

        print("Question:", answer.question)
        print("Model:", answer.model_name)
        print("\n", answer.answer)

        print("\n========== SOURCE REFERENCES ==========")

        for source in answer.sources:
            print(
                f"[{source.reference_id}] "
                f"{source.display_name}"
            )

        # -------------------------------------------------
        # CITATION VALIDATION INFORMATION
        # -------------------------------------------------

        print("\n========== CITATION VALIDATION ==========")

        validation_status = answer.validation_status

        print("Validation status:", validation_status)

        print(
            "Cited reference IDs:",
            list(answer.cited_reference_ids),
        )

        if answer.validation_errors:
            print("\nValidation errors:")

            for error in answer.validation_errors:
                print("-", error)

        if validation_status == "passed":
            print("Citation validation: PASSED")

        elif validation_status == "failed":
            print(
                "Citation validation: FAILED "
                "(safe fallback response returned)"
            )

        # -------------------------------------------------
        # VALIDATE WORKFLOW STATUS CONSISTENCY
        # -------------------------------------------------

        expected_workflow_status = {
            "passed": "completed",
            "failed": "validation_failed",
        }.get(validation_status)

        # -------------------------------------------------
        # GRAPH INTEGRATION CHECKS
        # -------------------------------------------------

        print("\n========== GRAPH INTEGRATION VALIDATION ==========")

        checks = {
            "Valid workflow status": workflow_status in {
                "completed",
                "validation_failed",
            },

            "Workflow status matches citation validation": (
                workflow_status == expected_workflow_status
            ),

            "Retrieval response available": retrieval is not None,

            "Evidence retrieved": retrieval.has_results,

            "Answer available": bool(answer.answer.strip()),

            "Source references available": answer.has_sources,

            "Citation validation result available": (
                validation_status in {"passed", "failed"}
            ),

            "Document filtering": all(
                source.document_id == DOCUMENT_ID
                for source in answer.sources
            ),

            "Revision filtering": all(
                source.revision_id == REVISION_ID
                for source in answer.sources
            ),
        }

        for description, passed in checks.items():
            print(
                f"{description}: "
                f"{'PASSED' if passed else 'FAILED'}"
            )

        failed_checks = [
            name
            for name, passed in checks.items()
            if not passed
        ]

        if failed_checks:
            raise AssertionError(
                f"Failed graph integration checks: {failed_checks}"
            )

        print("\nALL GRAPH INTEGRATION CHECKS PASSED.")

        # -------------------------------------------------
        # FINAL RESULT
        # -------------------------------------------------

        print("\n========== FINAL RESULT ==========")

        print("Graph integration: PASSED")

        if validation_status == "passed":
            print("Answer citation validation: PASSED")

        else:
            print(
                "Answer citation validation: FAILED "
                "(the graph correctly handled this result)"
            )

        print("Final workflow status:", workflow_status)

    finally:

        # Release Qdrant resources even if the test fails.
        retrieval_service.close()


if __name__ == "__main__":
    main()
