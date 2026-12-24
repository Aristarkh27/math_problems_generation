from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.dependencies import CurrentUser, SessionDep, SettingsDep
from app.schemas import ErrorResponse, RegisterRequest, TokenResponse, UserResponse
from app.security import create_token
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Create a regular user",
    responses={409: {"model": ErrorResponse, "description": "Username is taken"}},
)
def register(body: RegisterRequest, session: SessionDep) -> UserResponse:
    return UserResponse.model_validate(auth.register(session, body.username, body.password))


@router.post(
    "/token",
    summary="Exchange a username and password for a JWT",
    responses={401: {"model": ErrorResponse, "description": "Wrong username or password"}},
)
def issue_token(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
    settings: SettingsDep,
) -> TokenResponse:
    user = auth.authenticate(session, form.username, form.password)
    return TokenResponse(
        access_token=create_token(user.id, settings),
        expires_in=settings.jwt_expire_minutes * 60,
    )


@router.get(
    "/me",
    summary="Current user (JWT)",
    responses={401: {"model": ErrorResponse, "description": "No valid token"}},
)
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
