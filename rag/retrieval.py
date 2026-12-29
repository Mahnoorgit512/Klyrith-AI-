
from backend.config import USER_ID
from backend.services.document_service import get_user_documents

from rag.embeddings import generate_query_embedding
from rag.keyword_search import search_by_keyword
from rag.vector_store import search_similar


# Reciprocal Rank Fusion constant.
RRF_K = 60


def retrieve_context(
    question,
    limit=5,
    user_id=USER_ID
):
    """
    Retrieve document chunks using:

    1. PostgreSQL document ownership.
    2. Qdrant semantic retrieval.
    3. PostgreSQL keyword retrieval.
    4. Reciprocal Rank Fusion.

    Only completed documents belonging to the
    selected user are eligible.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError(
            "Question cannot be empty."
        )

    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        raise ValueError(
            "Limit must be greater than zero."
        )

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError(
            "A valid user ID is required."
        )

    # ==========================================
    # STEP 1: GET AUTHORIZED DOCUMENTS
    # ==========================================

    user_documents = get_user_documents(
        user_id
    )

    authorized_document_ids = {
        str(document["document_id"])

        for document in user_documents

        if (
            document.get("status") == "completed"
            and document.get("document_id") is not None
        )
    }

    # No authorized documents means no retrieval.
    if not authorized_document_ids:
        return []

    # Retrieve extra candidates before fusion.
    retrieval_limit = max(limit * 2, 10)

    # ==========================================
    # STEP 2: GENERATE QUERY EMBEDDING
    # ==========================================

    query_vector = generate_query_embedding(
        question
    )

    # ==========================================
    # STEP 3: SEMANTIC SEARCH
    # ==========================================

    semantic_results = search_similar(
        embedding=query_vector,
        limit=retrieval_limit,
        document_ids=list(authorized_document_ids),
        user_id=user_id
    )

    # ==========================================
    # STEP 4: KEYWORD SEARCH
    # ==========================================

    keyword_results = search_by_keyword(
        question=question,
        limit=retrieval_limit,
        user_id=user_id
    )

    # ==========================================
    # STEP 5: RECIPROCAL RANK FUSION
    # ==========================================

    combined_results = {}

    def get_chunk_key(chunk):

        return (
            str(chunk.get("document_id")),
            chunk.get("chunk_index")
        )

    # Process semantic results.

    for rank, result in enumerate(
        semantic_results,
        start=1
    ):

        payload = result.payload or {}

        metadata = payload.get("metadata") or {}

        document_id = metadata.get("document_id")
        metadata_user_id = metadata.get("user_id")

        # Defense-in-depth ownership validation.
        if (
            document_id is None
            or str(document_id) not in authorized_document_ids
            or metadata_user_id != user_id
        ):
            continue

        chunk = {
            "text": payload.get("text", ""),
            "source": metadata.get(
                "source",
                "Unknown"
            ),
            "document_id": document_id,
            "chunk_index": metadata.get(
                "chunk_index"
            ),
            "semantic_score": result.score,
            "keyword_score": None,
            "retrieval_method": "semantic",
            "rrf_score": 0
        }

        key = get_chunk_key(chunk)

        if (
            key[0] == "None"
            or not chunk["text"]
        ):
            continue

        chunk["rrf_score"] += (
            1 / (RRF_K + rank)
        )

        combined_results[key] = chunk

    # Process keyword results.

    for rank, result in enumerate(
        keyword_results,
        start=1
    ):

        key = get_chunk_key(result)

        # Defense-in-depth ownership validation.
        if (
            key[0] == "None"
            or key[0] not in authorized_document_ids
            or not result.get("text")
        ):
            continue

        if key not in combined_results:

            combined_results[key] = {
                "text": result["text"],
                "source": result["source"],
                "document_id": result["document_id"],
                "chunk_index": result["chunk_index"],
                "semantic_score": None,
                "keyword_score": result["score"],
                "retrieval_method": "keyword",
                "rrf_score": 0
            }

        else:

            combined_results[key]["keyword_score"] = (
                result["score"]
            )

            combined_results[key]["retrieval_method"] = (
                "hybrid"
            )

        combined_results[key]["rrf_score"] += (
            1 / (RRF_K + rank)
        )

    # ==========================================
    # STEP 6: SORT FUSED RESULTS
    # ==========================================

    retrieved_chunks = sorted(
        combined_results.values(),

        key=lambda chunk: chunk["rrf_score"],

        reverse=True
    )

    # Preserve compatibility with existing
    # reranking and generation services.

    for chunk in retrieved_chunks:

        chunk["score"] = chunk["rrf_score"]

    # ==========================================
    # STEP 7: RETURN FINAL RESULTS
    # ==========================================

    return retrieved_chunks[:limit]


def build_context(retrieved_chunks):
    """
    Convert retrieved chunks into readable
    context for the language model.
    """

    context_parts = []

    for index, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        context_parts.append(
            f"Source {index}: {chunk['source']}\n"
            f"Content: {chunk['text']}"
        )

    return "\n\n".join(context_parts)
