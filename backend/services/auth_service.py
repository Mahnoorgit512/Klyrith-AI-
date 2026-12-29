
import re
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from psycopg import IntegrityError

from backend.config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)
from backend.database import get_db_connection


password_hash = PasswordHash.recommended()


# ==========================================
# AUTHENTICATION CONFIGURATION
# ==========================================

def validate_auth_config():
    if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing or too short. "
            "Configure a secure secret in .env."
        )


# ==========================================
# INPUT VALIDATION
# ==========================================

def normalize_email(email):
    return email.strip().lower()


def validate_email(email):
    if not isinstance(email, str):
        raise ValueError("Please enter a valid email address.")

    email = normalize_email(email)

    if len(email) > 320:
        raise ValueError("Email address is too long.")

    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    if not re.match(pattern, email):
        raise ValueError("Please enter a valid email address.")

    return email


def validate_password(password):
    if not isinstance(password, str):
        raise ValueError("Please enter a valid password.")

    if len(password) < 12:
        raise ValueError(
            "Password must contain at least 12 characters."
        )

    if len(password) > 128:
        raise ValueError(
            "Password cannot exceed 128 characters."
        )

    return password


# ==========================================
# JWT TOKEN MANAGEMENT
# ==========================================

def create_access_token(user_id, email):
    validate_auth_config()

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
        "type": "access",
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token):
    validate_auth_config()

    return jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        options={
            "require": ["sub", "exp", "iat", "type"],
        },
    )


# ==========================================
# USER REGISTRATION
# ==========================================

def register_user(email, password):
    validate_auth_config()

    email = validate_email(email)
    validate_password(password)

    user_id = str(uuid.uuid4())
    hashed_password = password_hash.hash(password)

    try:
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO app_users (
                        user_id,
                        email,
                        password_hash
                    )
                    VALUES (%s, %s, %s)
                    RETURNING
                        user_id,
                        email,
                        created_at;
                    """,
                    (
                        user_id,
                        email,
                        hashed_password,
                    ),
                )

                row = cursor.fetchone()

        return {
            "user_id": str(row[0]),
            "email": row[1],
            "created_at": row[2],
        }

    except IntegrityError:
        raise ValueError(
            "An account with this email address already exists."
        )


# ==========================================
# USER LOGIN
# ==========================================

def authenticate_user(email, password):
    validate_auth_config()

    email = validate_email(email)

    if not isinstance(password, str) or not password:
        return None

    if len(password) > 128:
        return None

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    user_id,
                    email,
                    password_hash,
                    is_active
                FROM app_users
                WHERE LOWER(email) = %s;
                """,
                (email,),
            )

            user = cursor.fetchone()

    if user is None:
        return None

    user_id, stored_email, stored_hash, is_active = user

    if not is_active:
        return None

    if not password_hash.verify(password, stored_hash):
        return None

    return {
        "user_id": str(user_id),
        "email": stored_email,
    }


# ==========================================
# GET USER PROFILE
# ==========================================

def get_user_by_id(user_id):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    user_id,
                    email,
                    is_active,
                    created_at
                FROM app_users
                WHERE user_id = %s;
                """,
                (user_id,),
            )

            user = cursor.fetchone()

    if user is None or not user[2]:
        return None

    return {
        "user_id": str(user[0]),
        "email": user[1],
        "created_at": user[3],
    }
