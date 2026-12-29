
from fastembed import TextEmbedding


# Embedding model configuration
MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSION = 384

# Model is initialized only when needed
_embedding_model = None


def get_embedding_model():
    global _embedding_model

    if _embedding_model is None:
        print("Loading embedding model...")

        _embedding_model = TextEmbedding(
            model_name=MODEL_NAME
        )

        print("Embedding model loaded successfully!")

    return _embedding_model


def generate_document_embedding(text):
    if not text or not text.strip():
        raise ValueError("Document text cannot be empty.")

    model = get_embedding_model()

    embedding = next(
        model.embed([text])
    )

    return embedding.tolist()


def generate_query_embedding(query):
    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    model = get_embedding_model()

    embedding = next(
        model.query_embed(query)
    )

    return embedding.tolist()
