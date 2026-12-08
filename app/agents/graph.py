
"""
LangGraph workflow for the Enterprise Agentic AI Platform.

Responsibilities:
- Receive a user's technical question and organization context.
- Validate the workflow input.
- Retrieve relevant passages through RetrievalService.
- Check whether usable evidence was retrieved.
- Generate a grounded answer through RAGAnswerGenerator.
- Propagate citation-validation outcomes into workflow status.
- Return a safe response when no usable evidence is available.

This module coordinates existing services.
It does not:
- Extract or process documents.
- Generate embeddings directly.
- Search Qdrant directly.
- Modify database records.
- Execute machine operations or repair procedures.

Organization-level filtering is mandatory for every retrieval.

Retrieval and answer-generation errors are allowed to propagate.
The API layer will handle these errors and return appropriate
responses rather than silently presenting technical failures
as successful answers.
"""

from typing import NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.answer_generator import (
    RAGAnswer,
    RAGAnswerGenerator,
)
from app.services.retrieval import (
    RetrievalResponse,
    RetrievalService,
)


class RAGWorkflowState(TypedDict):
    """Data passed between nodes in the RAG workflow."""

    # Mandatory user question and organization context.
    query: str
    organization_id: str

    # Optional retrieval filters.
    department_id: NotRequired[str | None]
    type_id: NotRequired[str | None]
    document_id: NotRequired[str | None]
    revision_id: NotRequired[str | None]
    limit: NotRequired[int]

    # Outputs produced by workflow nodes.
    retrieval: NotRequired[RetrievalResponse | None]
    answer: NotRequired[RAGAnswer | None]
    status: NotRequired[str]


def build_rag_graph(
    retrieval_service: RetrievalService,
    answer_generator: RAGAnswerGenerator,
):
    """
    Build and compile the document-based RAG workflow.

    Dependencies are injected so that the workflow can be tested
    independently and existing services remain unchanged.

    Args:
        retrieval_service:
            Service responsible for embedding and Qdrant retrieval.

        answer_generator:
            Service responsible for grounded answer generation.

    Returns:
        A compiled LangGraph workflow.
    """

    # ---------------------------------------------------------
    # INPUT VALIDATION
    # ---------------------------------------------------------

    def validate_input(state: RAGWorkflowState) -> None:
        """Validate mandatory fields before retrieval."""

        query = state.get("query")
        organization_id = state.get("organization_id")
        limit = state.get("limit", 5)

        if not isinstance(query, str) or not query.strip():
            raise ValueError(
                "A non-empty search question is required."
            )

        if (
            not isinstance(organization_id, str)
            or not organization_id.strip()
        ):
            raise ValueError(
                "A valid organization ID is required."
            )

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit <= 0
        ):
            raise ValueError(
                "Retrieval limit must be a positive integer."
            )

    # ---------------------------------------------------------
    # EVIDENCE DETECTION
    # ---------------------------------------------------------

    def has_usable_evidence(
        retrieval: RetrievalResponse,
    ) -> bool:
        """
        Check whether retrieval contains at least one usable passage.

        Passage text may be available directly on the result object
        or inside its Qdrant payload.

        This follows the same text-reading behavior as the
        answer generator.
        """

        for result in retrieval.results:
            passage_text = getattr(result, "text", None)

            if passage_text is None:
                payload = getattr(result, "payload", None)

                if isinstance(payload, dict):
                    passage_text = payload.get("text", "")

            if isinstance(passage_text, str) and passage_text.strip():
                return True

        return False

    # ---------------------------------------------------------
    # ANSWER STATUS
    # ---------------------------------------------------------

    def determine_answer_status(answer: RAGAnswer) -> str:
        """
        Convert answer-validation results into workflow status.

        passed:
            Citation validation succeeded.

        failed:
            Citation validation failed.

        not_required:
            No usable evidence was available for answer generation.

        Unknown validation states are rejected rather than
        incorrectly reported as successful.
        """

        if answer.validation_status == "passed":
            return "completed"

        if answer.validation_status == "failed":
            return "validation_failed"

        if answer.validation_status == "not_required":
            return "no_evidence"

        raise ValueError(
            "Unexpected answer validation status: "
            f"{answer.validation_status!r}"
        )

    # ---------------------------------------------------------
    # NODE 1: RETRIEVE DOCUMENTS
    # ---------------------------------------------------------

    def retrieve_documents(
        state: RAGWorkflowState,
    ) -> dict:

        # Validate before accessing retrieval services.
        validate_input(state)

        retrieval = retrieval_service.retrieve(
            state["query"],
            organization_id=state["organization_id"],
            limit=state.get("limit", 5),
            department_id=state.get("department_id"),
            type_id=state.get("type_id"),
            document_id=state.get("document_id"),
            revision_id=state.get("revision_id"),
        )

        return {
            "retrieval": retrieval,
            "status": "retrieval_completed",
        }

    # ---------------------------------------------------------
    # ROUTER: CHECK RETRIEVAL EVIDENCE
    # ---------------------------------------------------------

    def route_after_retrieval(
        state: RAGWorkflowState,
    ) -> str:

        retrieval = state.get("retrieval")

        if retrieval is None:
            raise RuntimeError(
                "Retrieval node did not return a result."
            )

        if not isinstance(retrieval, RetrievalResponse):
            raise TypeError(
                "Expected a RetrievalResponse from RetrievalService."
            )

        if has_usable_evidence(retrieval):
            return "generate_answer"

        return "no_evidence"

    # ---------------------------------------------------------
    # NODE 2: GENERATE ANSWER
    # ---------------------------------------------------------

    def generate_answer(
        state: RAGWorkflowState,
    ) -> dict:

        retrieval = state.get("retrieval")

        if retrieval is None:
            raise RuntimeError(
                "Cannot generate an answer without retrieval results."
            )

        answer = answer_generator.generate(retrieval)

        if not isinstance(answer, RAGAnswer):
            raise TypeError(
                "Expected an RAGAnswer from RAGAnswerGenerator."
            )

        # Never mark an answer completed unless citation validation passed.
        status = determine_answer_status(answer)

        return {
            "answer": answer,
            "status": status,
        }

    # ---------------------------------------------------------
    # NODE 3: HANDLE NO EVIDENCE
    # ---------------------------------------------------------

    def handle_no_evidence(
        state: RAGWorkflowState,
    ) -> dict:

        retrieval = state.get("retrieval")

        if retrieval is None:
            raise RuntimeError(
                "Cannot handle missing evidence without retrieval results."
            )

        # RAGAnswerGenerator returns its predefined fallback
        # without invoking Ollama when no usable passages exist.
        answer = answer_generator.generate(retrieval)

        if not isinstance(answer, RAGAnswer):
            raise TypeError(
                "Expected an RAGAnswer from RAGAnswerGenerator."
            )

        if answer.validation_status != "not_required":
            raise RuntimeError(
                "Expected a no-evidence answer with validation status "
                "'not_required'."
            )

        return {
            "answer": answer,
            "status": "no_evidence",
        }

    # ---------------------------------------------------------
    # BUILD LANGGRAPH WORKFLOW
    # ---------------------------------------------------------

    workflow = StateGraph(RAGWorkflowState)

    workflow.add_node(
        "retrieve_documents",
        retrieve_documents,
    )

    workflow.add_node(
        "generate_answer",
        generate_answer,
    )

    workflow.add_node(
        "no_evidence",
        handle_no_evidence,
    )

    # Start with document retrieval.
    workflow.add_edge(
        START,
        "retrieve_documents",
    )

    # Select the next node based on usable retrieval evidence.
    workflow.add_conditional_edges(
        "retrieve_documents",
        route_after_retrieval,
        {
            "generate_answer": "generate_answer",
            "no_evidence": "no_evidence",
        },
    )

    # Both paths finish the workflow.
    workflow.add_edge(
        "generate_answer",
        END,
    )

    workflow.add_edge(
        "no_evidence",
        END,
    )

    return workflow.compile()


"""
IMPORT VERIFICATION COMMAND

> python -c "from app.agents.graph import RAGWorkflowState, build_rag_graph; print('LangGraph workflow module imported successfully'); print('State:', RAGWorkflowState.__name__); print('Builder:', build_rag_graph.__name__)"

OUTPUT:
--------------------------------------------
LangGraph workflow module imported successfully
State: RAGWorkflowState
Builder: build_rag_graph


This file can be individually tested from:

app>test_rag_graph.py

Additional integration test:

app>test_rag_graph_no_evidence.py
"""
