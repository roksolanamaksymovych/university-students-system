"""Перетворення ORM-сутностей у DTO з похідними полями (GRASP Information Expert)."""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.domain.student_state import status_title
from app.models import (
    AcademicDebt, DebtStatus, Grade, Group, ScheduleEntry, Specialty, Student, Teacher,
    TeachingAssignment, User,
)


def _username(session: Optional[Session], **filters) -> Optional[str]:
    if session is None:
        return None
    stmt = select(User.username).filter_by(**filters)
    return session.scalar(stmt)


def specialty_out(s: Specialty) -> schemas.SpecialtyOut:
    return schemas.SpecialtyOut(id=s.id, code=s.code, name=s.name, faculty_id=s.faculty_id,
                                faculty_name=s.faculty.name)


def group_out(g: Group) -> schemas.GroupOut:
    return schemas.GroupOut(id=g.id, name=g.name, course=g.course, specialty_id=g.specialty_id,
                            specialty_name=f"{g.specialty.code} {g.specialty.name}",
                            faculty_name=g.specialty.faculty.name, students_count=len(g.students))


def student_out(s: Student, session: Optional[Session] = None) -> schemas.StudentOut:
    g = s.group
    return schemas.StudentOut(
        id=s.id, last_name=s.last_name, first_name=s.first_name, middle_name=s.middle_name,
        full_name=s.full_name, record_book=s.record_book, email=s.email, phone=s.phone,
        group_id=s.group_id, group_name=g.name, course=g.course,
        specialty_name=f"{g.specialty.code} {g.specialty.name}", faculty_name=g.specialty.faculty.name,
        status=s.status, status_title=status_title(s.status), gpa=s.gpa,
        open_debts=sum(1 for d in s.debts if d.status == DebtStatus.OPEN),
        username=_username(session, student_id=s.id),
    )


def teacher_out(t: Teacher, session: Optional[Session] = None) -> schemas.TeacherOut:
    return schemas.TeacherOut(id=t.id, last_name=t.last_name, first_name=t.first_name,
                              middle_name=t.middle_name, full_name=t.full_name, position=t.position,
                              department=t.department, email=t.email,
                              username=_username(session, teacher_id=t.id))


def assignment_out(a: TeachingAssignment) -> schemas.AssignmentOut:
    return schemas.AssignmentOut(id=a.id, subject_id=a.subject_id, teacher_id=a.teacher_id,
                                 group_id=a.group_id, semester=a.semester, pairs_per_week=a.pairs_per_week,
                                 subject_name=a.subject.name, assessment_type=a.subject.assessment_type,
                                 credits=a.subject.credits, teacher_name=a.teacher.full_name,
                                 group_name=a.group.name)


def grade_out(g: Grade) -> schemas.GradeOut:
    a = g.assignment
    return schemas.GradeOut(id=g.id, student_id=g.student_id, student_name=g.student.full_name,
                            assignment_id=g.assignment_id, subject_name=a.subject.name,
                            teacher_name=a.teacher.full_name, semester=a.semester, credits=a.subject.credits,
                            assessment_type=a.subject.assessment_type, score=g.score, ects=g.ects,
                            national=g.national, passed=g.passed, attempt=g.attempt, graded_on=g.graded_on)


def debt_out(d: AcademicDebt) -> schemas.DebtOut:
    a = d.assignment
    attempts = sum(1 for g in d.student.grades if g.assignment_id == d.assignment_id)
    return schemas.DebtOut(id=d.id, student_id=d.student_id, student_name=d.student.full_name,
                           group_name=d.student.group.name, assignment_id=d.assignment_id,
                           subject_name=a.subject.name, teacher_name=a.teacher.full_name,
                           semester=a.semester, status=d.status, opened_on=d.opened_on,
                           closed_on=d.closed_on, attempts_used=attempts)


def schedule_out(e: ScheduleEntry) -> schemas.ScheduleEntryOut:
    a = e.assignment
    return schemas.ScheduleEntryOut(id=e.id, assignment_id=e.assignment_id, day_of_week=e.day_of_week,
                                    pair_number=e.pair_number, week_type=e.week_type, room=e.room,
                                    lesson_type=e.lesson_type, subject_name=a.subject.name,
                                    teacher_name=a.teacher.full_name, group_name=a.group.name)
