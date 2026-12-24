"""Objects injected into routes through Depends."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.classifier import TopicClassifier
from app.config import Settings
from app.errors import ForbiddenError, UnauthorizedError
from app.models import Role, User
from app.security import read_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_classifier(request: Request) -> TopicClassifier:
    classifier: TopicClassifier = request.app.state.classifier
    return classifier


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
ClassifierDep = Annotated[TopicClassifier, Depends(get_classifier)]


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], session: SessionDep, settings: SettingsDep
) -> User:
    user_id = read_token(token, settings)
    user = session.get(User, user_id) if user_id is not None else None
    if user is None:
        raise UnauthorizedError("Invalid or expired token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise ForbiddenError("Administrator rights are required")
    return user
