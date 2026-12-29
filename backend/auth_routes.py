
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.auth import get_current_user
from backend.services.auth_service import (
    register_user,
    authenticate_user,
    create_access_token,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


class SignupRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=128)


def build_auth_response(user):
    token = create_access_token(
        user_id=user["user_id"],
        email=user["email"],
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "user_id": user["user_id"],
            "email": user["email"],
        },
    }


@router.post(
    "/signup",
    status_code=status.HTTP_201_CREATED,
)
def signup(request: SignupRequest):
    try:
        user = register_user(
            email=request.email,
            password=request.password,
        )

        return build_auth_response(user)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )


@router.post("/login")
def login(request: LoginRequest):
    try:
        user = authenticate_user(
            email=request.email,
            password=request.password,
        )

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password.",
            )

        return build_auth_response(user)

    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )


@router.get("/me")
def get_profile(user=Depends(get_current_user)):
    return {
        "user": user,
    }
