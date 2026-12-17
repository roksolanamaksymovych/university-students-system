"""Залежності FastAPI: поточний користувач та перевірка ролей."""
from typing import Callable

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import decode_token
from app.domain.errors import Forbidden, Unauthorized
from app.models import Role, User


def get_current_user(authorization: str = Header(default=""), session: Session = Depends(get_session)) -> User:
    scheme, _, token = authorization.partition(" ")
    data = decode_token(token) if scheme.lower() == "bearer" and token else None
    if not data:
        raise Unauthorized("Потрібна авторизація")
    user = session.get(User, data["sub"])
    if user is None:
        raise Unauthorized("Користувача не знайдено")
    return user


def require(*roles: Role) -> Callable[..., User]:
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise Forbidden("Недостатньо прав для цієї дії")
        return user
    return checker


admin_only = require(Role.ADMIN)
staff_only = require(Role.ADMIN, Role.TEACHER)
any_user = get_current_user
