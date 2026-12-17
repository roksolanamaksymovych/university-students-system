"""Оцінки, заборгованості, журнал викладача, залікова книжка."""
from typing import List, Optional

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import admin_only, any_user, staff_only
from app.core.database import get_session
from app.domain.errors import Forbidden
from app.models import DebtStatus, Role, User
from app.repositories.repositories import DebtRepository, GradeRepository
from app.services import mappers
from app.services.academic_facade import AcademicFacade

router = APIRouter(prefix="/api", tags=["Оцінки та заборгованості"])


@router.post("/grades", response_model=schemas.GradeOut, status_code=201)
def record_grade(data: schemas.GradeIn, session: Session = Depends(get_session), user: User = Depends(staff_only)):
    return mappers.grade_out(AcademicFacade(session).record_grade(data, user))


@router.get("/grades", response_model=List[schemas.GradeOut])
def list_grades(student_id: Optional[int] = None, assignment_id: Optional[int] = None,
                session: Session = Depends(get_session), _: User = Depends(admin_only)):
    repo = GradeRepository(session)
    if student_id:
        grades = repo.by_student(student_id)
    elif assignment_id:
        grades = repo.by_assignment(assignment_id)
    else:
        grades = sorted(repo.all(), key=lambda g: (g.graded_on, g.id), reverse=True)[:300]
    return [mappers.grade_out(g) for g in grades]


@router.delete("/grades/{grade_id}", status_code=204)
def delete_grade(grade_id: int, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    AcademicFacade(session).delete_grade(grade_id)
    return Response(status_code=204)


@router.get("/debts", response_model=List[schemas.DebtOut])
def list_debts(status: Optional[DebtStatus] = None, student_id: Optional[int] = None,
               session: Session = Depends(get_session), _: User = Depends(staff_only)):
    return [mappers.debt_out(d) for d in DebtRepository(session).search(student_id=student_id, status=status)]


@router.get("/assignments/{assignment_id}/journal", response_model=schemas.JournalOut)
def journal(assignment_id: int, session: Session = Depends(get_session), user: User = Depends(staff_only)):
    return AcademicFacade(session).journal(assignment_id, user)


@router.get("/students/{student_id}/transcript", response_model=schemas.TranscriptOut)
def transcript(student_id: int, session: Session = Depends(get_session), user: User = Depends(any_user)):
    if user.role == Role.STUDENT and user.student_id != student_id:
        raise Forbidden("Студент може переглядати лише власну залікову книжку")
    return AcademicFacade(session).transcript(student_id)
