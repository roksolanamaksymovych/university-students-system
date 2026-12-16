"""Сервіси керування довідниками (адмін-панель).

Кожен сервіс відповідає за одну групу сутностей (SRP) і залежить від
репозиторіїв, а не від сесії БД напряму (DIP). Після змін публікується
подія ``DataChanged`` — підписники (наприклад, кеш звітів) реагують на неї.
"""
from typing import List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas
from app.core.security import hash_password
from app.domain.errors import Conflict
from app.domain.student_state import StudentContext
from app.events.bus import EventBus
from app.events.events import DataChanged, StudentStatusChanged
from app.models import (
    Faculty, Group, Role, Specialty, Student, StudentStatus, Subject, Teacher, TeachingAssignment, User,
)
from app.repositories.repositories import (
    AssignmentRepository, DebtRepository, FacultyRepository, GroupRepository, SpecialtyRepository,
    StudentRepository, SubjectRepository, TeacherRepository, UserRepository,
)


class _CrudService:
    """Спільна логіка CRUD для довідників (усунення дублювання, DRY)."""

    repo_cls = None
    model = None
    entity = "entity"

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = self.repo_cls(session)

    def list(self):
        return self.repo.list()

    def get(self, entity_id: int):
        return self.repo.get_or_404(entity_id)

    def create(self, data) -> object:
        obj = self._save(lambda: self.repo.add(self.model(**data.model_dump())))
        self._changed()
        return obj

    def update(self, entity_id: int, data) -> object:
        obj = self.get(entity_id)
        for key, value in data.model_dump().items():
            setattr(obj, key, value)
        self._save(self.session.flush)
        self._changed()
        return obj

    def delete(self, entity_id: int) -> None:
        obj = self.get(entity_id)
        self._save(lambda: self.repo.delete(obj))
        self._changed()

    def _save(self, action):
        try:
            with self.session.begin_nested():
                return action()
        except IntegrityError:
            raise Conflict("Операція порушує цілісність даних (дублікат або є пов'язані записи)")

    def _changed(self) -> None:
        EventBus().publish(DataChanged(self.entity))


class FacultyService(_CrudService):
    repo_cls, model, entity = FacultyRepository, Faculty, "faculty"


class SpecialtyService(_CrudService):
    repo_cls, model, entity = SpecialtyRepository, Specialty, "specialty"


class GroupService(_CrudService):
    repo_cls, model, entity = GroupRepository, Group, "group"


class SubjectService(_CrudService):
    repo_cls, model, entity = SubjectRepository, Subject, "subject"


class AssignmentService(_CrudService):
    repo_cls, model, entity = AssignmentRepository, TeachingAssignment, "assignment"

    def search(self, teacher_id: Optional[int] = None, group_id: Optional[int] = None,
               semester: Optional[int] = None) -> List[TeachingAssignment]:
        return self.repo.search(teacher_id=teacher_id, group_id=group_id, semester=semester)


class _PersonService(_CrudService):
    """Студенти та викладачі мають обліковий запис для входу в кабінет."""

    role: Role
    link_field: str

    def create(self, data, username: Optional[str] = None, password: Optional[str] = None):
        obj = super().create(data)
        if username:
            self.create_account(obj, username, password or username)
        return obj

    def create_account(self, obj, username: str, password: str) -> User:
        users = UserRepository(self.session)
        if users.by_username(username):
            raise Conflict(f"Логін «{username}» вже зайнятий")
        return users.add(User(username=username, password_hash=hash_password(password), role=self.role,
                              **{self.link_field: obj.id}))

    def set_password(self, entity_id: int, password: str) -> None:
        user = self.session.query(User).filter_by(**{self.link_field: entity_id}).first()
        if user is None:
            raise Conflict("Для цього запису не створено обліковий запис")
        user.password_hash = hash_password(password)


class StudentService(_PersonService):
    repo_cls, model, entity = StudentRepository, Student, "student"
    role, link_field = Role.STUDENT, "student_id"

    def search(self, **filters) -> List[Student]:
        return self.repo.search(**filters)

    def change_status(self, student_id: int, action: str) -> Student:
        """Відрахування / поновлення — делегується поточному стану (State)."""
        student = self.get(student_id)
        old = student.status
        ctx = StudentContext(student, DebtRepository(self.session).count_open(student_id))
        ctx.expel() if action == "expel" else ctx.reinstate()
        self.session.flush()
        bus = EventBus()
        bus.publish(StudentStatusChanged(self.session, student, old, student.status))
        bus.publish(DataChanged(self.entity))
        return student

    def update(self, entity_id: int, data):
        student = super().update(entity_id, data)
        if student.status is None:
            student.status = StudentStatus.ACTIVE
        return student


class TeacherService(_PersonService):
    repo_cls, model, entity = TeacherRepository, Teacher, "teacher"
    role, link_field = Role.TEACHER, "teacher_id"
