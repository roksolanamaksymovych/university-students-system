"""Доменні події системи."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.events.bus import DomainEvent
from app.models import AcademicDebt, Grade, Student, StudentStatus


@dataclass
class GradeRecorded(DomainEvent):
    session: Session
    grade: Grade


@dataclass
class DebtOpened(DomainEvent):
    session: Session
    debt: AcademicDebt


@dataclass
class DebtClosed(DomainEvent):
    session: Session
    debt: AcademicDebt


@dataclass
class StudentStatusChanged(DomainEvent):
    session: Session
    student: Student
    old_status: StudentStatus
    new_status: StudentStatus


@dataclass
class DataChanged(DomainEvent):
    """Довідникові дані змінено (студенти, групи, призначення) — для скидання кешів."""
    entity: str
