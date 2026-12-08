
"""
LangGraph no-evidence integration test.

Tests:
- Retrieval with a valid organization and nonexistent document.
- Conditional routing when no passages are retrieved.
- Safe fallback response.
- Absence of fabricated source references.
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

# Deliberately nonexistent UUID.
NONEXISTENT_DOCUMENT_ID = "00000000-0000-0000-0000-000000000099"

QUESTION = (
    "What is the maintenance history and replacement date "
    "of the furnace's main heating element?"
)


# ---------------------------------------------------------
# NO-EVIDENCE INTEGRATION TEST
# ---------------------------------------------------------

def main() -> None:

    retrieval_service = RetrievalService()
    answer_generator = RAGAnswerGenerator()

    try:

        print("\n========== LANGGRAPH NO-EVIDENCE TEST ==========")

        graph = build_rag_graph(
            retrieval_service=retrieval_service,
            answer_generator=answer_generator,
        )

        print("LangGraph workflow compiled successfully.")

        result = graph.invoke(
            {
                "query": QUESTION,
                "organization_id": ORGANIZATION_ID,
                "department_id": DEPARTMENT_ID,
                "type_id": TYPE_ID,
                "document_id": NONEXISTENT_DOCUMENT_ID,
                "limit": 5,
            }
        )

        retrieval = result.get("retrieval")
        answer = result.get("answer")

        print("\n========== WORKFLOW RESULTS ==========")

        print("Status:", result.get("status"))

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

        print("\n========== FALLBACK RESPONSE ==========")
        print(answer.answer)

        print("\n========== SOURCE REFERENCES ==========")

        print("Sources returned:", len(answer.sources))

        for source in answer.sources:
            print(source.display_name)

        # -------------------------------------------------
        # VALIDATION
        # -------------------------------------------------

        checks = {
            "No-evidence branch selected": (
                result.get("status") == "no_evidence"
            ),
            "Retrieval response available": retrieval is not None,
            "Zero passages retrieved": retrieval.total_results == 0,
            "No evidence available": not retrieval.has_results,
            "Fallback answer available": bool(answer.answer.strip()),
            "No source references fabricated": len(answer.sources) == 0,
            "Correct question returned": answer.question == QUESTION,
        }

        print("\n========== VALIDATION ==========")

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
                f"Failed checks: {failed_checks}"
            )

        print("\nALL NO-EVIDENCE CHECKS PASSED.")

    finally:

        retrieval_service.close()


if __name__ == "__main__":
    main()


"""
TEST RUN
-------

> python -m app.test_rag_graph_no_evidence

OUTPUT:
-------
========== LANGGRAPH NO-EVIDENCE TEST ==========
LangGraph workflow compiled successfully.

========== WORKFLOW RESULTS ==========
Status: no_evidence
Retrieved passages: 0
Evidence available: False

========== FALLBACK RESPONSE ==========
I could not find usable information in the retrieved technical manuals to answer this question. 
Please provide additional relevant documentation or refine the search question.

========== SOURCE REFERENCES ==========
Sources returned: 0

========== VALIDATION ==========
No-evidence branch selected: PASSED
Retrieval response available: PASSED
Zero passages retrieved: PASSED
No evidence available: PASSED
Fallback answer available: PASSED
No source references fabricated: PASSED
Correct question returned: PASSED

ALL NO-EVIDENCE CHECKS PASSED.


"""