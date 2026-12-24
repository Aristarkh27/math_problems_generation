from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, UnauthorizedError
from app.models import Role, User
from app.security import hash_password, verify_password


def register(session: Session, username: str, password: str, role: Role = Role.USER) -> User:
    user = User(username=username, password_hash=hash_password(password), role=role)
    session.add(user)
    try:
        session.commit()
    except IntegrityError as error:  # the unique constraint also covers simultaneous requests
        session.rollback()
        raise ConflictError("Username is already taken") from error
    return user


def authenticate(session: Session, username: str, password: str) -> User:
    # Usernames never contain NUL, and PostgreSQL would reject such a query.
    user = (
        session.scalar(select(User).where(User.username == username))
        if "\x00" not in username
        else None
    )
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise UnauthorizedError("Incorrect username or password")
    return user
