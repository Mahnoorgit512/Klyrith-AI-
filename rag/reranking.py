
from flashrank import Ranker, RerankRequest


_ranker = None


def get_reranker():
    """
    Load FlashRank once and reuse the model.
    """

    global _ranker

    if _ranker is None:
        print("Loading FlashRank reranking model...")

        _ranker = Ranker(
            model_name="ms-marco-MiniLM-L-12-v2"
        )

        print("FlashRank model loaded successfully!")

    return _ranker


def rerank_chunks(question, retrieved_chunks, limit=5):
    """
    Reorder retrieved chunks according to their
    relevance to the user's question.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if limit <= 0:
        raise ValueError("Limit must be greater than zero.")

    if not retrieved_chunks:
        return []

    ranker = get_reranker()

    passages = []

    for index, chunk in enumerate(retrieved_chunks):
        passages.append({
            "id": str(index),
            "text": chunk.get("text", ""),
            "meta": {
                "source": chunk.get("source", "Unknown"),
                "document_id": chunk.get("document_id"),
                "chunk_index": chunk.get("chunk_index")
            }
        })

    rerank_request = RerankRequest(
        query=question,
        passages=passages
    )

    reranked_results = ranker.rerank(rerank_request)

    reranked_chunks = []

    for result in reranked_results:
        original_index = int(result["id"])

        chunk = dict(retrieved_chunks[original_index])

        chunk["rerank_score"] = float(result["score"])

        reranked_chunks.append(chunk)

    return reranked_chunks[:limit]
