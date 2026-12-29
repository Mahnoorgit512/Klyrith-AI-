
from backend.database import get_db_connection


def _row_to_dict(cursor, row):
    if row is None:
        return None

    columns = [column.name for column in cursor.description]
    return dict(zip(columns, row))


def _validate_user_id(user_id):
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")


def register_document(
    document_id,
    user_id,
    source,
    file_name,
    file_type,
    content_hash=None,
    status="pending"
):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    _validate_user_id(user_id)

    if not file_name or not file_name.strip():
        raise ValueError("File name cannot be empty.")

    query = """
        INSERT INTO documents (
            document_id,
            user_id,
            source,
            file_name,
            file_type,
            content_hash,
            status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (document_id)
        DO NOTHING
        RETURNING *
    """

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                query,
                (
                    document_id,
                    user_id,
                    source,
                    file_name,
                    file_type,
                    content_hash,
                    status
                )
            )

            result = _row_to_dict(cursor, cursor.fetchone())

            if result is None:
                raise ValueError("Document ID already exists.")

            return result


def update_document_status(
    document_id,
    status,
    chunk_count=None,
    user_id=None
):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    _validate_user_id(user_id)

    query = """
        UPDATE documents
        SET status = %s,
            chunk_count = COALESCE(%s, chunk_count),
            updated_at = CURRENT_TIMESTAMP
        WHERE document_id = %s
          AND user_id = %s
        RETURNING *
    """

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                query,
                (status, chunk_count, document_id, user_id)
            )

            return _row_to_dict(cursor, cursor.fetchone())


def get_user_documents(user_id):
    _validate_user_id(user_id)

    query = """
        SELECT *
        FROM documents
        WHERE user_id = %s
        ORDER BY created_at DESC
    """

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (user_id,))
            rows = cursor.fetchall()
            columns = [column.name for column in cursor.description]

            return [dict(zip(columns, row)) for row in rows]


def get_document(document_id, user_id):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    _validate_user_id(user_id)

    query = """
        SELECT *
        FROM documents
        WHERE document_id = %s
          AND user_id = %s
    """

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (document_id, user_id))
            return _row_to_dict(cursor, cursor.fetchone())


def delete_document_record(document_id, user_id):
    if not document_id:
        raise ValueError("Document ID cannot be empty.")

    _validate_user_id(user_id)

    query = """
        DELETE FROM documents
        WHERE document_id = %s
          AND user_id = %s
        RETURNING *
    """

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (document_id, user_id))
            return _row_to_dict(cursor, cursor.fetchone())
