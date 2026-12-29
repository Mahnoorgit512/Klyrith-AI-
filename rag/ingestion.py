
from uuid import uuid4, uuid5, NAMESPACE_URL

from qdrant_client import models

from rag.chunking import chunk_text
from rag.embeddings import get_embedding_model
from rag.vector_store import initialize_collection, COLLECTION_NAME

from backend.services.chunk_service import store_document_chunks


def ingest_text(
    document_text,
    source,
    document_id=None,
    chunk_size=150,
    overlap=30,
    user_id=None
):
    if not document_text or not document_text.strip():
        raise ValueError("Document text cannot be empty.")

    if not source or not source.strip():
        raise ValueError("Document source cannot be empty.")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    if document_id is None:
        document_id = str(uuid4())

    chunks = chunk_text(
        document_text,
        chunk_size=chunk_size,
        overlap=overlap
    )

    if not chunks:
        raise ValueError("No document chunks were generated.")

    print(f"Document divided into {len(chunks)} chunks.")
    print("Generating embeddings for document chunks...")

    embedding_model = get_embedding_model()
    embeddings = list(embedding_model.embed(chunks))

    if len(embeddings) != len(chunks):
        raise ValueError("Embedding count does not match chunk count.")

    points = []

    for index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        point_id = str(
            uuid5(
                NAMESPACE_URL,
                f"klyrith:{document_id}:{index}"
            )
        )

        points.append(
            models.PointStruct(
                id=point_id,
                vector=embedding.tolist(),
                payload={
                    "text": chunk,
                    "metadata": {
                        "document_id": document_id,
                        "user_id": user_id,
                        "source": source,
                        "chunk_index": index,
                        "total_chunks": len(chunks)
                    }
                }
            )
        )

    client = initialize_collection()

    # Only replace vectors belonging to this
    # specific document and its owner.
    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=str(document_id))
                    ),
                    models.FieldCondition(
                        key="metadata.user_id",
                        match=models.MatchValue(value=user_id)
                    )
                ]
            )
        ),
        wait=True
    )

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
        wait=True
    )

    print("Document successfully indexed in Qdrant!")

    stored_chunks = store_document_chunks(
        document_id=document_id,
        chunks=chunks,
        user_id=user_id
    )

    print("Document chunks successfully stored in PostgreSQL!")

    return {
        "document_id": document_id,
        "source": source,
        "total_chunks": len(chunks),
        "stored_points": len(points),
        "stored_chunks": stored_chunks
    }
