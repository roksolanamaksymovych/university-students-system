from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import any_user
from app.core.database import get_session
from app.core.security import create_token, verify_password
from app.domain.errors import Unauthorized
from app.models import User
from app.repositories.repositories import UserRepository

router = APIRouter(prefix="/api/auth", tags=["Авторизація"])


def user_out(user: User) -> schemas.UserOut:
    name = user.username
    if user.student:
        name = user.student.full_name
    elif user.teacher:
        name = user.teacher.full_name
    elif user.role.value == "admin":
        name = "Адміністратор (деканат)"
    return schemas.UserOut(id=user.id, username=user.username, role=user.role, student_id=user.student_id,
                           teacher_id=user.teacher_id, display_name=name)


@router.post("/login", response_model=schemas.TokenOut)
def login(data: schemas.LoginIn, session: Session = Depends(get_session)):
    user = UserRepository(session).by_username(data.username.strip())
    if user is None or not verify_password(data.password, user.password_hash):
        raise Unauthorized("Невірний логін або пароль")
    return schemas.TokenOut(access_token=create_token(user.id, user.role.value), user=user_out(user))


@router.get("/me", response_model=schemas.UserOut)
def me(user: User = Depends(any_user)):
    return user_out(user)
