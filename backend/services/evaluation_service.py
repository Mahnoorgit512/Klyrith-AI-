
import logging
import re

logger = logging.getLogger(__name__)

# Supports Klyrith's document, web, and unified source references.
REFERENCE_PATTERN = re.compile(r"\[(?:S|D|W)\d+\]")


def evaluate_response(result):
    """
    Evaluate response quality signals without claiming
    factual correctness.
    """

    result = result if isinstance(result, dict) else {}

    answer = result.get("answer", "")
    sources = result.get("sources", [])
    citations = result.get("citations", [])

    if not isinstance(answer, str):
        answer = ""

    if not isinstance(sources, list):
        sources = []

    if not isinstance(citations, list):
        citations = []

    route = result.get("route") or "unknown"
    mode = result.get("generation_mode") or "unknown"

    warnings = []
    checks = {}

    # ANSWER CHECK
    checks["answer_present"] = bool(answer.strip())
    checks["answer_length"] = len(answer)

    if not answer.strip():
        warnings.append("The generated answer is empty.")

    # SOURCE REFERENCE VALIDATION
    valid_references = {
        str(source["reference"])
        for source in sources
        if isinstance(source, dict)
        and source.get("reference")
    }

    answer_references = set(
        REFERENCE_PATTERN.findall(answer)
    )

    used_reference_ids = {
        reference[1:-1]
        for reference in answer_references
    }

    unknown_references = (
        used_reference_ids - valid_references
    )

    checks["citation_references_valid"] = (
        not unknown_references
    )

    checks["unknown_references"] = sorted(
        unknown_references
    )

    if unknown_references:
        warnings.append(
            "The answer contains references that do not "
            "match the returned source list."
        )

    unused_sources = sorted(
        valid_references - used_reference_ids
    )

    checks["unused_sources_count"] = len(unused_sources)

    # RETRIEVAL METADATA
    try:
        retrieved = int(result.get("retrieved_chunks") or 0)
        reranked = int(result.get("reranked_chunks") or 0)
    except (ValueError, TypeError):
        retrieved = 0
        reranked = 0
        warnings.append(
            "Retrieval metadata contains invalid counts."
        )

    checks["retrieved_chunks"] = retrieved
    checks["reranked_chunks"] = reranked

    checks["retrieval_counts_consistent"] = (
        retrieved >= reranked >= 0
    )

    if not checks["retrieval_counts_consistent"]:
        warnings.append(
            "Retrieval counts are inconsistent."
        )

    # SOURCE CONSISTENCY
    if mode in {
        "documents",
        "web",
        "hybrid",
        "tool_augmented"
    } and not sources:
        warnings.append(
            "An evidence-based response returned no sources."
        )

    web_sources = [
        source for source in sources
        if isinstance(source, dict)
        and (
            source.get("type") == "web"
            or source.get("url")
        )
    ]

    document_sources = [
        source for source in sources
        if isinstance(source, dict)
        and (
            source.get("type") == "document"
            or source.get("document_id") is not None
            or source.get("chunks")
        )
    ]

    if mode == "web" and not web_sources:
        warnings.append(
            "Web response did not return identifiable web sources."
        )

    if mode == "documents" and not document_sources:
        warnings.append(
            "Document response did not return identifiable document sources."
        )

    checks["source_count"] = len(sources)
    checks["document_source_count"] = len(document_sources)
    checks["web_source_count"] = len(web_sources)
    checks["citation_count"] = len(citations)
    checks["route"] = route
    checks["generation_mode"] = mode

    # TOOL METADATA
    tools_used = result.get("tools_used", [])

    if not isinstance(tools_used, list):
        tools_used = []
        warnings.append("Tool metadata is invalid.")

    checks["tools_used"] = tools_used
    checks["tool_count"] = len(tools_used)

    # FINAL STATUS
    checks["warning_count"] = len(warnings)

    if not checks["answer_present"]:
        status = "failed"
    elif warnings:
        status = "needs_review"
    else:
        status = "passed"

    evaluation = {
        "status": status,
        "checks": checks,
        "warnings": warnings
    }

    logger.info(
        "Klyrith response evaluation: %s",
        evaluation
    )

    return evaluation
