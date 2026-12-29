
from qdrant_client import models

from backend.database import get_db_connection
from rag.vector_store import (
    initialize_collection,
    COLLECTION_NAME
)


def main():
    print("Starting Qdrant ownership metadata repair...")

    # Get authoritative ownership from PostgreSQL.
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT document_id, user_id
                FROM documents
                WHERE document_id IS NOT NULL
                  AND user_id IS NOT NULL;
            """)

            documents = cursor.fetchall()

    ownership_map = {
        str(document_id): str(user_id)
        for document_id, user_id in documents
    }

    client = initialize_collection()

    updated_points = 0
    unmatched_points = 0
    next_page = None

    try:
        while True:
            points, next_page = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=100,
                offset=next_page,
                with_payload=True,
                with_vectors=False
            )

            for point in points:
                payload = point.payload or {}
                metadata = payload.get("metadata") or {}

                document_id = metadata.get("document_id")

                if not document_id:
                    unmatched_points += 1
                    continue

                user_id = ownership_map.get(str(document_id))

                if not user_id:
                    unmatched_points += 1
                    continue

                # Preserve every existing metadata field.
                # Replace only the malformed user_id value.
                corrected_metadata = dict(metadata)
                corrected_metadata["user_id"] = user_id

                client.set_payload(
                    collection_name=COLLECTION_NAME,
                    payload=corrected_metadata,
                    points=[point.id],
                    key="metadata",
                    wait=True
                )

                updated_points += 1

            if next_page is None:
                break

        print("\nMetadata repair completed.")
        print(f"Vectors repaired: {updated_points}")
        print(f"Unmatched vectors: {unmatched_points}")

    finally:
        client.close()


if __name__ == "__main__":
    main()
