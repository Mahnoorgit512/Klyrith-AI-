
from pathlib import Path
from uuid import uuid4

from qdrant_client import QdrantClient, models


COLLECTION_NAME = "klyrith_knowledge"
VECTOR_SIZE = 384

PROJECT_ROOT = Path(__file__).resolve().parent.parent
QDRANT_PATH = PROJECT_ROOT / "qdrant_storage"

_client = None


def get_qdrant_client():
    global _client

    if _client is None:
        _client = QdrantClient(path=str(QDRANT_PATH))

    return _client


def initialize_collection():
    client = get_qdrant_client()

    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE
            )
        )
        print("Qdrant collection created successfully!")

    return client


def store_embedding(text, embedding, metadata=None):
    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    if len(embedding) != VECTOR_SIZE:
        raise ValueError(
            f"Expected {VECTOR_SIZE} dimensions, received {len(embedding)}."
        )

    if not isinstance(metadata, dict):
        raise ValueError("Metadata must be a dictionary.")

    if not isinstance(metadata.get("user_id"), str) or not metadata["user_id"].strip():
        raise ValueError("A valid user ID is required in metadata.")

    if not metadata.get("document_id"):
        raise ValueError("Document ID is required in metadata.")

    client = initialize_collection()

    point_id = str(uuid4())

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            models.PointStruct(
                id=point_id,
                vector=embedding,
                payload={
                    "text": text,
                    "metadata": metadata
                }
            )
        ],
        wait=True
    )

    return point_id


def search_similar(
    embedding,
    limit=5,
    document_ids=None,
    user_id=None
):
    if len(embedding) != VECTOR_SIZE:
        raise ValueError(
            f"Expected {VECTOR_SIZE} dimensions, received {len(embedding)}."
        )

    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        raise ValueError("Limit must be greater than zero.")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    if document_ids is None:
        raise ValueError(
            "Authorized document IDs are required for semantic search."
        )

    authorized_ids = list(dict.fromkeys(
        str(document_id)
        for document_id in document_ids
        if document_id is not None
    ))

    if not authorized_ids:
        return []

    must_conditions = [
        models.FieldCondition(
            key="metadata.document_id",
            match=models.MatchAny(any=authorized_ids)
        ),
        models.FieldCondition(
            key="metadata.user_id",
            match=models.MatchValue(value=user_id)
        )
    ]

    client = initialize_collection()

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=embedding,
        limit=limit,
        with_payload=True,
        query_filter=models.Filter(
            must=must_conditions
        )
    )

    return results.points


def delete_document_embeddings(document_id, user_id=None):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required for deletion.")

    conditions = [
        models.FieldCondition(
            key="metadata.document_id",
            match=models.MatchValue(value=str(document_id))
        ),
        models.FieldCondition(
            key="metadata.user_id",
            match=models.MatchValue(value=user_id)
        )
    ]

    client = initialize_collection()

    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=models.FilterSelector(
            filter=models.Filter(must=conditions)
        ),
        wait=True
    )

    print(f"Qdrant vectors deleted for document: {document_id}")
