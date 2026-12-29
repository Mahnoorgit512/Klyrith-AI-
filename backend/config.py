
import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

MODEL = "openai/gpt-oss-120b"

# Retained for local CLI compatibility.
# Authenticated API requests must use the JWT user's ID.
USER_ID = "local_user"

RAG_RETRIEVAL_LIMIT = 5

# Authentication configuration.
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def validate_config():
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is missing from .env")

    missing = [
        key for key, value in DB_CONFIG.items()
        if not value
    ]

    if missing:
        raise ValueError(
            f"Missing database configuration: {', '.join(missing)}"
        )
