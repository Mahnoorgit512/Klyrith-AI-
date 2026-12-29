
import json
import logging
import re

logger = logging.getLogger(__name__)


VALID_ROUTES = {
    "general",
    "web",
    "documents",
    "memory",
    "hybrid",
}


# =========================================================
# ROUTING KEYWORDS
# =========================================================

WEB_KEYWORDS = (
    "latest",
    "current",
    "today",
    "recent",
    "news",
    "this week",
    "this month",
    "search online",
    "on the internet",
    "new research",
    "current price",
    "recent developments",
    "look up online",
    "search the web",
)

DOCUMENT_KEYWORDS = (
    "my document",
    "my documents",
    "uploaded document",
    "uploaded file",
    "my pdf",
    "my files",
    "according to my",
    "in my uploaded",
    "from my document",
    "in the pdf",
    "in my file",
    "uploaded documents",
)

MEMORY_KEYWORDS = (
    "what do you remember",
    "what do you know about me",
    "what did i tell you",
    "my previous conversations",
    "my preferences",
    "remember when",
    "what have you saved",
    "what is my name",
    "what are my goals",
    "what do you know about my",
)


# =========================================================
# JSON PARSING
# =========================================================

def _extract_json(content):
    """Extract a JSON object from the model response."""

    if not content:
        raise ValueError("Router returned an empty response.")

    content = content.strip()

    if content.startswith("```"):
        content = re.sub(
            r"^```(?:json)?\s*",
            "",
            content,
            flags=re.IGNORECASE,
        )

        content = re.sub(r"\s*```$", "", content)

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Router did not return valid JSON.")

    return json.loads(content[start:end + 1])


# =========================================================
# KEYWORD ROUTING
# =========================================================

def _keyword_route(
    question,
    has_private_documents,
    has_memory,
):
    """
    Identify obvious routes without spending an LLM API call.

    Returns None when the question needs LLM classification.
    """

    text = question.lower()

    needs_web = any(
        keyword in text
        for keyword in WEB_KEYWORDS
    )

    needs_documents = (
        has_private_documents
        and any(
            keyword in text
            for keyword in DOCUMENT_KEYWORDS
        )
    )

    needs_memory = (
        has_memory
        and any(
            keyword in text
            for keyword in MEMORY_KEYWORDS
        )
    )

    # Both private documents and external research are required.
    if needs_web and needs_documents:
        return {
            "route": "hybrid",
            "reason": "The question requires private documents and web research.",
        }

    if needs_documents:
        return {
            "route": "documents",
            "reason": "The question explicitly refers to uploaded documents.",
        }

    if needs_web:
        return {
            "route": "web",
            "reason": "The question requires current or external information.",
        }

    if needs_memory:
        return {
            "route": "memory",
            "reason": "The question asks about saved personal information.",
        }

    return None


# =========================================================
# FALLBACK ROUTING
# =========================================================

def _fallback_route(
    question,
    has_private_documents,
    has_memory,
):
    """Use conservative keyword routing if LLM routing fails."""

    result = _keyword_route(
        question=question,
        has_private_documents=has_private_documents,
        has_memory=has_memory,
    )

    if result:
        return result["route"]

    return "general"


# =========================================================
# ROUTE AVAILABILITY VALIDATION
# =========================================================

def _validate_route(
    route,
    has_private_documents,
    has_memory,
):
    """Ensure the selected route has the required information."""

    if route not in VALID_ROUTES:
        return "general"

    if route == "documents" and not has_private_documents:
        return "general"

    if route == "memory" and not has_memory:
        return "general"

    if route == "hybrid" and not has_private_documents:
        return "web"

    return route


# =========================================================
# MAIN QUERY ROUTER
# =========================================================

def route_query(
    question,
    groq_client,
    model,
    has_private_documents=False,
    has_memory=False,
):
    """
    Select the appropriate Klyrith information route.

    general:
        General LLM knowledge and conversation.

    documents:
        Private document retrieval.

    web:
        Public web research.

    memory:
        Saved personal information.

    hybrid:
        Private documents and public web research.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")

    question = question.strip()

    # -----------------------------------------------------
    # 1. HANDLE OBVIOUS ROUTES WITHOUT AN LLM REQUEST
    # -----------------------------------------------------

    keyword_result = _keyword_route(
        question=question,
        has_private_documents=has_private_documents,
        has_memory=has_memory,
    )

    if keyword_result:
        logger.info(
            "Query routed to %s. Reason: %s",
            keyword_result["route"],
            keyword_result["reason"],
        )

        return keyword_result

    # -----------------------------------------------------
    # 2. USE GROQ FOR AMBIGUOUS QUESTIONS
    # -----------------------------------------------------

    system_prompt = """
You are the query router for Klyrith AI.

Choose exactly one route:

general:
Ordinary conversation, explanations, coding, education,
mathematics, brainstorming and general knowledge.

documents:
Questions specifically about uploaded private documents.

web:
Questions requiring current information, recent developments,
online research or external verification.

memory:
Questions about personal facts and preferences saved
from previous conversations.

hybrid:
Questions that genuinely require BOTH private document
evidence AND public web research.

RULES:

- Never choose documents when no private documents exist.
- Never choose memory when no saved memories exist.
- Use hybrid only when both sources are genuinely required.
- Do not use web for ordinary educational questions.
- Do not use documents merely because documents exist.
- Do not use memory for unrelated questions.
- Return JSON only.

Required format:

{
    "route": "general",
    "reason": "Short explanation."
}
"""

    context = f"""
Private documents available: {has_private_documents}
Personal memory available: {has_memory}

User question:
{question}
"""

    try:
        response = groq_client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": context,
                },
            ],
            temperature=0,
        )

        content = response.choices[0].message.content

        result = _extract_json(content)

        route = str(
            result.get("route", "general")
        ).lower().strip()

        reason = str(
            result.get("reason", "")
        ).strip()

        if route not in VALID_ROUTES:
            raise ValueError(
                f"Invalid route returned: {route}"
            )

        route = _validate_route(
            route=route,
            has_private_documents=has_private_documents,
            has_memory=has_memory,
        )

        logger.info(
            "Query routed to %s. Reason: %s",
            route,
            reason,
        )

        return {
            "route": route,
            "reason": reason or "LLM query classification.",
        }

    except Exception:
        logger.exception(
            "LLM query routing failed. Using fallback routing."
        )

        fallback = _fallback_route(
            question=question,
            has_private_documents=has_private_documents,
            has_memory=has_memory,
        )

        return {
            "route": fallback,
            "reason": "Keyword-based fallback routing.",
        }
