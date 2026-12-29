
from backend.config import USER_ID
from backend.database import get_db_connection


def search_by_keyword(
    question,
    limit=10,
    user_id=USER_ID
):
    """
    Search completed document chunks in PostgreSQL
    using full-text search for one specific user.
    """

    if not question or not question.strip():
        raise ValueError(
            "Question cannot be empty."
        )

    if limit <= 0:
        raise ValueError(
            "Limit must be greater than zero."
        )

    if not user_id:
        raise ValueError(
            "User ID cannot be empty."
        )

    query = """
        WITH search_query AS (
            SELECT websearch_to_tsquery(
                'english',
                %s
            ) AS query
        )

        SELECT
            dc.chunk_text AS text,
            dc.document_id,
            dc.chunk_index,
            d.file_name AS source,

            ts_rank_cd(
                dc.search_vector,
                search_query.query
            ) AS score

        FROM document_chunks dc

        JOIN documents d
            ON dc.document_id = d.document_id

        CROSS JOIN search_query

        WHERE
            d.status = 'completed'
            AND d.user_id = %s
            AND dc.search_vector @@ search_query.query

        ORDER BY score DESC

        LIMIT %s
    """

    with get_db_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute(
                query,
                (
                    question,
                    user_id,
                    limit
                )
            )

            columns = [
                column.name
                for column in cursor.description
            ]

            rows = cursor.fetchall()

            return [
                dict(zip(columns, row))
                for row in rows
            ]
