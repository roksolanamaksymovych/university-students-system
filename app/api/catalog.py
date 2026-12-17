"""REST-контролери довідників (GRASP Controller): лише приймають запит,
викликають сервіс і перетворюють результат у DTO."""
from typing import Callable, List, Optional, Type

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import admin_only, any_user, staff_only
from app.core.database import get_session
from app.domain.errors import Forbidden
from app.models import Role, StudentStatus, User
from app.services import mappers
from app.services.catalog_service import (
    AssignmentService, FacultyService, GroupService, SpecialtyService, StudentService, SubjectService,
    TeacherService,
)


def crud_router(prefix: str, tag: str, service_cls, in_schema: Type[BaseModel], out_schema: Type[BaseModel],
                to_out: Callable, read_dep=any_user, with_list: bool = True) -> APIRouter:
    """Генерує типові CRUD-маршрути: GET список, GET по id, POST, PUT, DELETE."""
    router = APIRouter(prefix=prefix, tags=[tag])

    if with_list:
        @router.get("", response_model=List[out_schema])
        def list_items(session: Session = Depends(get_session), _: User = Depends(read_dep)):
            return [to_out(x) for x in service_cls(session).list()]

    @router.get("/{item_id}", response_model=out_schema)
    def get_item(item_id: int, session: Session = Depends(get_session), _: User = Depends(read_dep)):
        return to_out(service_cls(session).get(item_id))

    @router.post("", response_model=out_schema, status_code=201)
    def create_item(data: in_schema, session: Session = Depends(get_session), _: User = Depends(admin_only)):
        return to_out(service_cls(session).create(data))

    @router.put("/{item_id}", response_model=out_schema)
    def update_item(item_id: int, data: in_schema, session: Session = Depends(get_session),
                    _: User = Depends(admin_only)):
        return to_out(service_cls(session).update(item_id, data))

    @router.delete("/{item_id}", status_code=204)
    def delete_item(item_id: int, session: Session = Depends(get_session), _: User = Depends(admin_only)):
        service_cls(session).delete(item_id)
        return Response(status_code=204)

    return router


faculties = crud_router("/api/faculties", "Факультети", FacultyService, schemas.FacultyIn, schemas.FacultyOut,
                        schemas.FacultyOut.model_validate)
specialties = crud_router("/api/specialties", "Спеціальності", SpecialtyService, schemas.SpecialtyIn,
                          schemas.SpecialtyOut, mappers.specialty_out)
groups = crud_router("/api/groups", "Групи", GroupService, schemas.GroupIn, schemas.GroupOut, mappers.group_out)
subjects = crud_router("/api/subjects", "Предмети", SubjectService, schemas.SubjectIn, schemas.SubjectOut,
                       schemas.SubjectOut.model_validate)


# ---------------- студенти ----------------
class StudentCreate(schemas.StudentIn):
    username: Optional[str] = None
    password: Optional[str] = None


students = APIRouter(prefix="/api/students", tags=["Студенти"])


@students.get("", response_model=List[schemas.StudentOut])
def list_students(faculty_id: Optional[int] = None, specialty_id: Optional[int] = None,
                  group_id: Optional[int] = None, course: Optional[int] = None,
                  status: Optional[StudentStatus] = None, q: Optional[str] = None,
                  session: Session = Depends(get_session), _: User = Depends(staff_only)):
    found = StudentService(session).search(faculty_id=faculty_id, specialty_id=specialty_id, group_id=group_id,
                                           course=course, status=status, q=q)
    return [mappers.student_out(s, session) for s in found]


@students.get("/{student_id}", response_model=schemas.StudentOut)
def get_student(student_id: int, session: Session = Depends(get_session), _: User = Depends(staff_only)):
    return mappers.student_out(StudentService(session).get(student_id), session)


@students.post("", response_model=schemas.StudentOut, status_code=201)
def create_student(data: StudentCreate, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    base = schemas.StudentIn(**data.model_dump(exclude={"username", "password"}))
    student = StudentService(session).create(base, data.username, data.password)
    return mappers.student_out(student, session)


@students.put("/{student_id}", response_model=schemas.StudentOut)
def update_student(student_id: int, data: schemas.StudentIn, session: Session = Depends(get_session),
                   _: User = Depends(admin_only)):
    return mappers.student_out(StudentService(session).update(student_id, data), session)


@students.delete("/{student_id}", status_code=204)
def delete_student(student_id: int, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    StudentService(session).delete(student_id)
    return Response(status_code=204)


@students.post("/{student_id}/status", response_model=schemas.StudentOut)
def change_status(student_id: int, data: schemas.StatusChangeIn, session: Session = Depends(get_session),
                  _: User = Depends(admin_only)):
    return mappers.student_out(StudentService(session).change_status(student_id, data.action), session)


@students.post("/{student_id}/password", status_code=204)
def set_student_password(student_id: int, data: schemas.PasswordIn, session: Session = Depends(get_session),
                         _: User = Depends(admin_only)):
    StudentService(session).set_password(student_id, data.password)
    return Response(status_code=204)


# ---------------- викладачі ----------------
class TeacherCreate(schemas.TeacherIn):
    username: Optional[str] = None
    password: Optional[str] = None


teachers = crud_router("/api/teachers", "Викладачі", TeacherService, schemas.TeacherIn, schemas.TeacherOut,
                       mappers.teacher_out, with_list=False)


@teachers.get("", response_model=List[schemas.TeacherOut])
def list_teachers(session: Session = Depends(get_session), _: User = Depends(any_user)):
    return [mappers.teacher_out(t, session) for t in TeacherService(session).list()]


@teachers.post("/with-account", response_model=schemas.TeacherOut, status_code=201)
def create_teacher(data: TeacherCreate, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    base = schemas.TeacherIn(**data.model_dump(exclude={"username", "password"}))
    return mappers.teacher_out(TeacherService(session).create(base, data.username, data.password), session)


@teachers.post("/{teacher_id}/password", status_code=204)
def set_teacher_password(teacher_id: int, data: schemas.PasswordIn, session: Session = Depends(get_session),
                         _: User = Depends(admin_only)):
    TeacherService(session).set_password(teacher_id, data.password)
    return Response(status_code=204)


# ---------------- навчальні доручення ----------------
assignments = crud_router("/api/assignments", "Навчальні доручення", AssignmentService, schemas.AssignmentIn,
                          schemas.AssignmentOut, mappers.assignment_out, read_dep=staff_only, with_list=False)


@assignments.get("", response_model=List[schemas.AssignmentOut])
def list_assignments(teacher_id: Optional[int] = None, group_id: Optional[int] = None,
                     semester: Optional[int] = None, session: Session = Depends(get_session),
                     user: User = Depends(staff_only)):
    if user.role == Role.TEACHER:
        if teacher_id not in (None, user.teacher_id):
            raise Forbidden("Викладач бачить лише власні доручення")
        teacher_id = user.teacher_id
    found = AssignmentService(session).search(teacher_id=teacher_id, group_id=group_id, semester=semester)
    return [mappers.assignment_out(a) for a in found]


routers = [faculties, specialties, groups, subjects, students, teachers, assignments]
