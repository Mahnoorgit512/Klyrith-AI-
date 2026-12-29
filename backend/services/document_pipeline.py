
import hashlib
from uuid import uuid4

from backend.config import USER_ID

from backend.services.document_service import (
    register_document,
    update_document_status,
    get_document,
    delete_document_record
)

from rag.ingestion import ingest_text
from rag.vector_store import delete_document_embeddings


def ingest_document(
    document_text,
    file_name,
    file_type,
    user_id=USER_ID
):
    if not document_text or not document_text.strip():
        raise ValueError("Document text cannot be empty.")

    if not file_name or not file_name.strip():
        raise ValueError("File name cannot be empty.")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    content_hash = hashlib.sha256(
        document_text.encode("utf-8")
    ).hexdigest()

    # Each uploaded document gets its own identity.
    document_id = str(uuid4())

    register_document(
        document_id=document_id,
        user_id=user_id,
        source=file_name,
        file_name=file_name,
        file_type=file_type,
        content_hash=content_hash,
        status="processing"
    )

    try:
        result = ingest_text(
            document_text=document_text,
            source=file_name,
            document_id=document_id,
            user_id=user_id
        )

        updated = update_document_status(
            document_id=document_id,
            status="completed",
            chunk_count=result["total_chunks"],
            user_id=user_id
        )

        if updated is None:
            raise RuntimeError(
                "Document ownership verification failed."
            )

        return {
            **result,
            "file_name": file_name,
            "file_type": file_type,
            "status": "completed"
        }

    except Exception:
        # Remove partially created vectors if ingestion fails.
        try:
            delete_document_embeddings(
                document_id=document_id,
                user_id=user_id
            )
        except Exception:
            pass

        update_document_status(
            document_id=document_id,
            status="failed",
            user_id=user_id
        )

        raise


def delete_document(document_id, user_id=USER_ID):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    document = get_document(
        document_id=document_id,
        user_id=user_id
    )

    if document is None:
        return None

    # Verify ownership before removing vectors.
    delete_document_embeddings(
        document_id=document_id,
        user_id=user_id
    )

    return delete_document_record(
        document_id=document_id,
        user_id=user_id
    )
