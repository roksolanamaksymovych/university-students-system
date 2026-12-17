"""Персональні кабінети: студент і викладач працюють лише зі своїми даними."""
from typing import List

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import require
from app.core.database import get_session
from app.models import Role, User
from app.repositories.repositories import AssignmentRepository, NotificationRepository
from app.services import mappers
from app.services.academic_facade import AcademicFacade
from app.services.schedule_service import ScheduleService

router = APIRouter(prefix="/api/me", tags=["Кабінети"])
student_only = require(Role.STUDENT)
teacher_only = require(Role.TEACHER)


@router.get("/transcript", response_model=schemas.TranscriptOut)
def my_transcript(session: Session = Depends(get_session), user: User = Depends(student_only)):
    return AcademicFacade(session).transcript(user.student_id)


@router.get("/schedule", response_model=List[schemas.ScheduleEntryOut])
def my_schedule(session: Session = Depends(get_session), user: User = Depends(require(Role.STUDENT, Role.TEACHER))):
    service = ScheduleService(session)
    entries = (service.by_group(user.student.group_id) if user.role == Role.STUDENT
               else service.by_teacher(user.teacher_id))
    return [mappers.schedule_out(e) for e in entries]


@router.get("/notifications", response_model=List[schemas.NotificationOut])
def my_notifications(session: Session = Depends(get_session), user: User = Depends(student_only)):
    return NotificationRepository(session).for_student(user.student_id)


@router.post("/notifications/read", status_code=204)
def mark_read(session: Session = Depends(get_session), user: User = Depends(student_only)):
    for n in NotificationRepository(session).for_student(user.student_id):
        n.is_read = True
    return Response(status_code=204)


@router.get("/assignments", response_model=List[schemas.AssignmentOut])
def my_assignments(session: Session = Depends(get_session), user: User = Depends(teacher_only)):
    return [mappers.assignment_out(a) for a in AssignmentRepository(session).search(teacher_id=user.teacher_id)]


@router.get("/teacher", response_model=schemas.TeacherOut)
def my_teacher_profile(session: Session = Depends(get_session), user: User = Depends(teacher_only)):
    return mappers.teacher_out(user.teacher, session)
