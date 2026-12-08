
"""
RAG answer generation and citation validation.

Responsibilities:
- Convert retrieved document passages into a grounded answer.
- Use the configured Ollama chat model.
- Assign stable source references to retrieved passages.
- Validate citation syntax and verify that cited references exist.
- Return a safe response when evidence is missing or citations are invalid.

This module does not:
- Retrieve documents or generate embeddings.
- Modify the vector database.
- Guarantee semantic correctness of every statement.
- Execute machine operations or maintenance procedures.
"""
import logging
logger = logging.getLogger(__name__)
from dataclasses import dataclass
import re
from typing import Iterable, Sequence

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from app.core.config import settings
from app.services.retrieval import RetrievalResponse


@dataclass(frozen=True)
class SourceReference:
    """
    Metadata identifying one retrieved document passage.

    reference_id:
        Short reference used in generated answers, such as S1 or S2.

    The remaining fields identify the original document and passage.
    """

    reference_id: str
    source_filename: str
    page_number: int | None
    document_id: str | None
    revision_id: str | None
    chunk_id: str | None
    retrieval_score: float | None

    @property
    def display_name(self) -> str:
        """Return a readable source name for API responses and interfaces."""
        if self.page_number is not None:
            return f"{self.source_filename}, page {self.page_number}"

        return self.source_filename


@dataclass(frozen=True)
class CitationValidationResult:
    """
    Result of deterministic citation-format validation.

    This validates citation syntax and reference existence. It does not
    determine whether the cited passage semantically supports a claim.
    """

    is_valid: bool
    cited_reference_ids: tuple[str, ...]
    errors: tuple[str, ...]

    @property
    def has_citations(self) -> bool:
        """Indicate whether at least one valid-format citation was found."""
        return bool(self.cited_reference_ids)


@dataclass(frozen=True)
class RAGAnswer:
    """
    Final answer returned by the RAG answer generator.

    sources:
        All usable passages supplied to the language model.

    cited_reference_ids:
        References actually cited in the generated answer.

    validation_status:
        passed       - citation checks passed.
        failed       - citation checks failed or model output was empty.
        not_required - no usable evidence was available.
    """

    question: str
    answer: str
    sources: list[SourceReference]
    model_name: str
    validation_status: str = "not_required"
    cited_reference_ids: tuple[str, ...] = ()
    validation_errors: tuple[str, ...] = ()

    @property
    def has_sources(self) -> bool:
        """Return True when usable retrieved sources are available."""
        return bool(self.sources)

    @property
    def cited_sources(self) -> list[SourceReference]:
        """Return only the sources cited in the generated answer."""
        cited_ids = set(self.cited_reference_ids)

        return [
            source
            for source in self.sources
            if source.reference_id in cited_ids
        ]


class RAGAnswerGenerator:
    """
    Generate evidence-grounded answers using retrieved document passages.

    Citation validation is deliberately deterministic. The language model
    generates the answer, while Python checks citation syntax and verifies
    that every cited reference belongs to the supplied source set.
    """

    NO_EVIDENCE_ANSWER = (
        "I could not find sufficient information in the available documents "
        "to answer this question. Please provide more specific details or "
        "make sure the relevant document has been uploaded and processed."
    )

    INVALID_CITATION_ANSWER = (
        "I could not produce an answer with valid source citations. "
        "Please try rephrasing your question or consult the relevant "
        "technical document."
    )

    SYSTEM_PROMPT = """
You are an industrial technical-document question-answering assistant.

Your task is to answer questions using ONLY the supplied document passages.

EVIDENCE AND ACCURACY
1. Treat the supplied passages as the only factual evidence.
2. Never invent procedures, specifications, causes, values, warnings,
   troubleshooting steps, or maintenance instructions.
3. Do not add explanations or recommendations unless the passages support them.
4. Preserve the exact meaning and conditions stated in the documents.
5. Do not confuse alarm activation with alarm reset.
6. Do not confuse heater power cutoff with power restoration.
7. Do not confuse restarting temperature control with restarting a machine.
8. Preserve distinctions between different operating conditions and procedures.
9. If evidence is incomplete, state what the documents establish and what
   they do not establish.
10. Do not claim that other parts of a document contain no information unless
    the supplied evidence establishes that conclusion. Retrieved passages
    may represent only part of a document.

CITATIONS
11. Every factual answer must include citations to the supplied passages.
12. Use only the reference identifiers provided in the passages.
13. Write citations individually, using the format [S1] or [S2].
14. Never combine references in one citation. Do not write [S1, S2].
15. Place citations immediately after the factual statement they support.
16. Never invent a source identifier.
17. Do not cite a source that was not supplied.

ANSWER QUALITY
18. Answer the question directly.
19. Use concise, technically precise language.
20. Use numbered steps when explaining a documented sequence.
21. Include documented frequencies, values, conditions, and warnings when relevant.
22. Do not turn a general inspection instruction into a specific repair procedure.
23. Do not present assumptions as documented facts.
24. If the supplied passages do not answer the question, say so clearly.
25. When a question asks for a procedure or method, identify all
    relevant operations described in the supplied passages.
26. Preserve every distinct documented step, condition, frequency,
    precaution, and operational instruction relevant to the question.

27. Present procedural instructions in their original logical order.
    Do not omit later steps merely to make the answer shorter.

28. Do not summarize a multi-step procedure so broadly that important
    operational details are lost.

29. If multiple passages describe different parts of the same procedure,
    combine the supported information and cite each relevant passage.

30. If the supplied passages contain only part of a procedure, explain
    which details are available and explicitly identify what is missing.

31. Never fill gaps in a procedure using general industrial knowledge
    or assumptions.

FINAL CHECK
Before responding, check that:
- Every factual statement is grounded in the supplied passages.
- Every citation uses an individual reference such as [S1].
- Every cited reference exists in the supplied passages.
- No unsupported explanation or negative claim has been added.
"""

    HUMAN_PROMPT = """
Question:
{question}

Retrieved document passages:
{context}

Answer the question using only these passages.

Use individual citations such as [S1] immediately after supported statements.
Do not combine citations. Do not invent missing information.
If the passages do not contain enough evidence, state that clearly.
"""

    def __init__(self) -> None:
        """Initialize the configured Ollama model and answer-generation chain."""

        self.llm = ChatOllama(
            model=settings.ollama_chat_model,
            base_url=settings.ollama_base_url,
            temperature=0.0,
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.SYSTEM_PROMPT),
                ("human", self.HUMAN_PROMPT),
            ]
        )

        self.chain = self.prompt | self.llm | StrOutputParser()

        self.model_name = settings.ollama_chat_model

    @staticmethod
    def validate_citations(
        answer: str,
        available_reference_ids: Iterable[str],
    ) -> CitationValidationResult:
        """
        Validate citation syntax and reference existence.

        Accepted:
            The procedure is documented [S1].

        Rejected:
            The procedure is documented without a citation.
            The procedure is documented [S99] when S99 is unavailable.
            The procedure is documented [S1, S2].
            The procedure is documented [S 1].

        This function does not assess whether a cited passage actually
        supports the sentence in which the citation appears.
        """

        if not isinstance(answer, str) or not answer.strip():
            return CitationValidationResult(
                is_valid=False,
                cited_reference_ids=(),
                errors=("The generated answer is empty.",),
            )

        available_ids = set(available_reference_ids)
        cited_ids: list[str] = []
        errors: list[str] = []

        # Examine each bracketed expression that resembles a citation.
        bracket_expressions = re.findall(r"\[([^\]]*)\]", answer)

        for expression in bracket_expressions:
            if not re.search(r"S\s*\d", expression, flags=re.IGNORECASE):
                continue

            # A citation must contain exactly one identifier, for example S1.
            single_match = re.fullmatch(
                r"\s*(S\d+)\s*",
                expression,
                flags=re.IGNORECASE,
            )

            if single_match is None:
                reference_matches = re.findall(
                    r"S\s*\d+",
                    expression,
                    flags=re.IGNORECASE,
                )

                if len(reference_matches) > 1:
                    errors.append(
                        f"Combined citation is not allowed: [{expression}]."
                    )
                else:
                    errors.append(
                        f"Malformed citation format: [{expression}]."
                    )

                continue

            reference_id = single_match.group(1).upper()

            if reference_id not in available_ids:
                errors.append(
                    f"Citation [{reference_id}] refers to an unavailable source."
                )
                continue

            if reference_id not in cited_ids:
                cited_ids.append(reference_id)

        # Also detect citation-like identifiers written outside square brackets.
        text_without_bracketed_expressions = re.sub(
            r"\[[^\]]*\]",
            "",
            answer,
        )

        if re.search(
            r"\bS\s*\d+\b",
            text_without_bracketed_expressions,
            flags=re.IGNORECASE,
        ):
            errors.append(
                "A source identifier was found without square brackets."
            )

        if not cited_ids and not errors:
            errors.append(
                "The answer does not contain a valid source citation."
            )

        return CitationValidationResult(
            is_valid=not errors,
            cited_reference_ids=tuple(cited_ids),
            errors=tuple(errors),
        )

    @staticmethod
    def _read_result_value(
        result: object,
        payload: dict,
        attribute_name: str,
        payload_key: str,
        default: object = None,
    ) -> object:
        """
        Read a value from a retrieval result or its payload.

        Retrieval result objects may expose some metadata as attributes,
        while Qdrant-backed results may keep it in the payload.
        """

        value = getattr(result, attribute_name, None)

        if value is not None:
            return value

        return payload.get(payload_key, default)

    def _prepare_context(
        self,
        retrieval: RetrievalResponse,
    ) -> tuple[str, list[SourceReference]]:
        """
        Prepare retrieved passages and assign stable references S1, S2, etc.

        Empty passages are excluded because they cannot provide useful
        evidence to the language model.
        """

        context_parts: list[str] = []
        sources: list[SourceReference] = []

        for result in retrieval.results:
            payload_value = getattr(result, "payload", None)
            payload = (
                payload_value
                if isinstance(payload_value, dict)
                else {}
            )

            text_value = getattr(result, "text", None)

            if text_value is None:
                text_value = payload.get("text", "")

            passage_text = str(text_value).strip()

            if not passage_text:
                continue

            reference_id = f"S{len(sources) + 1}"

            source_filename = self._read_result_value(
                result,
                payload,
                "source_filename",
                "source_filename",
                payload.get("filename", "Unknown document"),
            )

            page_number = self._read_result_value(
                result,
                payload,
                "page_number",
                "page_number",
            )

            document_id = self._read_result_value(
                result,
                payload,
                "document_id",
                "document_id",
            )

            revision_id = self._read_result_value(
                result,
                payload,
                "revision_id",
                "revision_id",
            )

            chunk_id = self._read_result_value(
                result,
                payload,
                "chunk_id",
                "chunk_id",
                getattr(result, "id", None),
            )

            retrieval_score = self._read_result_value(
                result,
                payload,
                "score",
                "score",
            )

            source = SourceReference(
                reference_id=reference_id,
                source_filename=str(source_filename),
                page_number=(
                    int(page_number)
                    if page_number is not None
                    else None
                ),
                document_id=(
                    str(document_id)
                    if document_id is not None
                    else None
                ),
                revision_id=(
                    str(revision_id)
                    if revision_id is not None
                    else None
                ),
                chunk_id=(
                    str(chunk_id)
                    if chunk_id is not None
                    else None
                ),
                retrieval_score=(
                    float(retrieval_score)
                    if retrieval_score is not None
                    else None
                ),
            )

            sources.append(source)

            context_parts.append(
                f"[{reference_id}]\n"
                f"Document: {source.source_filename}\n"
                f"Page: {source.page_number}\n"
                f"Passage:\n{passage_text}"
            )

        return "\n\n".join(context_parts), sources

    
    def generate(self, retrieval: RetrievalResponse) -> RAGAnswer:
        """
        Generate an evidence-grounded answer from retrieved passages.

        The generated answer must pass deterministic citation validation.

        If the first answer contains invalid citations, the model receives
        one correction attempt. The corrected answer must pass the same
        validation rules before it can be returned as successful.
        """

        if not isinstance(retrieval, RetrievalResponse):
            raise TypeError(
                "retrieval must be an instance of RetrievalResponse."
            )

        if not isinstance(retrieval.query, str) or not retrieval.query.strip():
            raise ValueError("The retrieval query cannot be empty.")

        context, sources = self._prepare_context(retrieval)

        # Do not call the language model when there is no usable evidence.
        if not sources:
            return RAGAnswer(
                question=retrieval.query,
                answer=self.NO_EVIDENCE_ANSWER,
                sources=[],
                model_name=self.model_name,
                validation_status="not_required",
            )

        available_reference_ids = [
            source.reference_id
            for source in sources
        ]

        # First answer-generation attempt.
        generated_answer = self.chain.invoke(
            {
                "question": retrieval.query,
                "context": context,
            }
        )

        if not isinstance(generated_answer, str) or not generated_answer.strip():
            return RAGAnswer(
                question=retrieval.query,
                answer=self.INVALID_CITATION_ANSWER,
                sources=sources,
                model_name=self.model_name,
                validation_status="failed",
                validation_errors=(
                    "The model returned an empty answer.",
                ),
            )

        validation = self.validate_citations(
            answer=generated_answer,
            available_reference_ids=available_reference_ids,
        )

        # Give the model one opportunity to correct invalid citations.
        if not validation.is_valid:
            logger.warning(
                "Initial RAG citation validation failed: %s. "
                "Requesting one correction attempt.",
                validation.errors,
            )

            correction_question = (
                f"{retrieval.query}\n\n"
                "IMPORTANT CITATION CORRECTION:\n"
                "Your previous answer did not pass citation validation.\n"
                f"Validation errors: {validation.errors}\n"
                "Rewrite the complete answer using only the supplied "
                "document passages.\n"
                "Every citation must contain exactly one source identifier, "
                "such as [S1] or [S2].\n"
                "Never use citation ranges such as [S1-S5].\n"
                "Never combine identifiers such as [S1, S2].\n"
                "Use only source identifiers actually supplied in the "
                "passages.\n"
                "Return only the corrected answer."
            )

            generated_answer = self.chain.invoke(
                {
                    "question": correction_question,
                    "context": context,
                }
            )

            if (
                not isinstance(generated_answer, str)
                or not generated_answer.strip()
            ):
                logger.warning(
                    "RAG citation correction returned an empty answer."
                )

                return RAGAnswer(
                    question=retrieval.query,
                    answer=self.INVALID_CITATION_ANSWER,
                    sources=sources,
                    model_name=self.model_name,
                    validation_status="failed",
                    validation_errors=(
                        "The citation correction attempt returned "
                        "an empty answer.",
                    ),
                )

            # Validate the corrected answer using the same strict rules.
            validation = self.validate_citations(
                answer=generated_answer,
                available_reference_ids=available_reference_ids,
            )

        # Never return an answer whose citations remain invalid.
        if not validation.is_valid:
            logger.warning(
                "RAG citation validation failed after correction. "
                "Errors: %s",
                validation.errors,
            )

            return RAGAnswer(
                question=retrieval.query,
                answer=self.INVALID_CITATION_ANSWER,
                sources=sources,
                model_name=self.model_name,
                validation_status="failed",
                validation_errors=validation.errors,
            )

        return RAGAnswer(
            question=retrieval.query,
            answer=generated_answer.strip(),
            sources=sources,
            model_name=self.model_name,
            validation_status="passed",
            cited_reference_ids=validation.cited_reference_ids,
        )
