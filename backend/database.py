
import psycopg

from backend.config import DB_CONFIG, validate_config


def get_db_connection():
    validate_config()
    return psycopg.connect(**DB_CONFIG)
