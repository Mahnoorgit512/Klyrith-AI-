
from backend.database import get_db_connection


def store_document_chunks(document_id, chunks, user_id):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    if not chunks:
        raise ValueError("Document chunks cannot be empty.")

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    with get_db_connection() as connection:
        with connection.cursor() as cursor:

            # Verify that this document belongs to the user.
            cursor.execute(
                """
                SELECT 1
                FROM documents
                WHERE document_id = %s
                  AND user_id = %s
                """,
                (document_id, user_id)
            )

            if cursor.fetchone() is None:
                raise PermissionError(
                    "Document does not belong to this user."
                )

            # Delete previous chunks only for this user's document.
            cursor.execute(
                """
                DELETE FROM document_chunks dc
                USING documents d
                WHERE dc.document_id = d.document_id
                  AND dc.document_id = %s
                  AND d.user_id = %s
                """,
                (document_id, user_id)
            )

            # Insert the replacement chunks.
            cursor.executemany(
                """
                INSERT INTO document_chunks (
                    document_id,
                    chunk_index,
                    chunk_text
                )
                VALUES (%s, %s, %s)
                """,
                [
                    (document_id, index, chunk)
                    for index, chunk in enumerate(chunks)
                ]
            )

    return len(chunks)
