
import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.services.auth_service import (
    decode_access_token,
    get_user_by_id,
)


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    ),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required or session expired.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = decode_access_token(
            credentials.credentials
        )

        if payload.get("type") != "access":
            raise unauthorized

        user_id = payload.get("sub")

        if not user_id:
            raise unauthorized

        user = get_user_by_id(user_id)

        if user is None:
            raise unauthorized

        return user

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized
