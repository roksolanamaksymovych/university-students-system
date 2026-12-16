"""Фасад академічних операцій — GoF Facade.

Виставлення оцінки зачіпає багато підсистем: репозиторії, налаштування,
ланцюжок валідаторів (Chain of Responsibility), фабрику типів контролю
(Factory Method), шину подій (Observer), яка в свою чергу оновлює борги
(State) і середній бал (Strategy). ``AcademicFacade`` надає контролерам
кілька простих методів і приховує цю взаємодію.
"""
from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app import schemas
from app.domain.assessment import creator_for
from app.domain.errors import Forbidden
from app.domain.grade_validation import GradeRequest, build_grade_validation_chain
from app.domain.student_state import StudentContext
from app.events.bus import EventBus
from app.events.events import GradeRecorded
from app.models import DebtStatus, Grade, Role, StudentStatus, User
from app.repositories.repositories import (
    AssignmentRepository, DebtRepository, GradeRepository, StudentRepository,
)
from app.services import mappers
from app.services.gpa_service import GpaService
from app.services.settings_service import SettingsService


class AcademicFacade:
    def __init__(self, session: Session, bus: Optional[EventBus] = None) -> None:
        self.session = session
        self.bus = bus or EventBus()
        self.students = StudentRepository(session)
        self.assignments = AssignmentRepository(session)
        self.grades = GradeRepository(session)
        self.debts = DebtRepository(session)
        self.settings = SettingsService(session)
        self.gpa = GpaService(session)
        self._validator = build_grade_validation_chain()

    # ---------------- оцінювання ----------------
    def record_grade(self, data: schemas.GradeIn, actor: User) -> Grade:
        student = self.students.get_or_404(data.student_id)
        assignment = self.assignments.get_or_404(data.assignment_id)
        self._ensure_can_grade(actor, assignment.teacher_id)

        previous = self.grades.attempts(student.id, assignment.id)
        self._validator.handle(GradeRequest(student=student, assignment=assignment, score=data.score,
                                            previous_attempts=previous,
                                            max_attempts=self.settings.get_int("max_attempts")))

        result = creator_for(assignment.subject.assessment_type,
                             self.settings.get_int("pass_threshold")).evaluate(data.score)
        grade = self.grades.add(Grade(student=student, assignment=assignment, score=result.score,
                                      ects=result.ects, national=result.national, passed=result.passed,
                                      attempt=len(previous) + 1, graded_on=data.graded_on or date.today()))
        self.bus.publish(GradeRecorded(self.session, grade))
        self.session.flush()
        return grade

    def delete_grade(self, grade_id: int) -> None:
        """Видалення помилково виставленої оцінки (лише адміністратор) з перерахунком стану."""
        grade = self.grades.get_or_404(grade_id)
        student, assignment_id = grade.student, grade.assignment_id
        self.grades.delete(grade)
        remaining = self.grades.attempts(student.id, assignment_id)
        debt = self.debts.open_debt(student.id, assignment_id)
        if not remaining and debt:
            self.debts.delete(debt)
        if self.debts.count_open(student.id) == 0 and student.status == StudentStatus.DEBTOR:
            StudentContext(student, 0).on_debts_cleared()
        self.gpa.recalculate(student)

    @staticmethod
    def _ensure_can_grade(actor: User, teacher_id: int) -> None:
        if actor.role == Role.ADMIN:
            return
        if actor.role == Role.TEACHER and actor.teacher_id == teacher_id:
            return
        raise Forbidden("Оцінки з дисципліни може виставляти лише викладач, що її веде, або адміністратор")

    # ---------------- залікова книжка ----------------
    def transcript(self, student_id: int) -> schemas.TranscriptOut:
        student = self.students.get_or_404(student_id)
        grades = self.grades.by_student(student_id)
        final = self.gpa.final_grades(student_id).values()
        return schemas.TranscriptOut(
            student=mappers.student_out(student, self.session),
            grades=[mappers.grade_out(g) for g in grades],
            debts=[mappers.debt_out(d) for d in self.debts.search(student_id=student_id)],
            gpa=student.gpa,
            gpa_method=self.gpa.calculator().strategy.title,
            earned_credits=sum(g.assignment.subject.credits for g in final if g.passed),
        )

    # ---------------- журнал викладача ----------------
    def journal(self, assignment_id: int, actor: User) -> schemas.JournalOut:
        assignment = self.assignments.get_or_404(assignment_id)
        if actor.role == Role.TEACHER and actor.teacher_id != assignment.teacher_id:
            raise Forbidden("Це не ваша дисципліна")
        max_attempts = self.settings.get_int("max_attempts")
        by_student: Dict[int, List[Grade]] = defaultdict(list)
        for g in self.grades.by_assignment(assignment_id):
            by_student[g.student_id].append(g)

        rows = []
        for st in self.students.by_group(assignment.group_id):
            attempts = by_student.get(st.id, [])
            passed = any(g.passed for g in attempts)
            rows.append(schemas.JournalRow(
                student_id=st.id, student_name=st.full_name, record_book=st.record_book, status=st.status,
                attempts=[mappers.grade_out(g) for g in attempts],
                final_score=attempts[-1].score if attempts else None, passed=passed,
                can_grade=(not passed and len(attempts) < max_attempts
                           and st.status != StudentStatus.EXPELLED),
            ))
        return schemas.JournalOut(assignment=mappers.assignment_out(assignment), max_attempts=max_attempts,
                                  pass_threshold=self.settings.get_int("pass_threshold"), rows=rows)

    # ---------------- статистика для дашборду ----------------
    def dashboard(self) -> Dict[str, object]:
        students = self.students.list()
        grades = self.grades.all()
        open_debts = self.debts.search(status=DebtStatus.OPEN)
        gpas = [s.gpa for s in students if s.gpa is not None]
        return {
            "students": len(students),
            "active": sum(1 for s in students if s.status == StudentStatus.ACTIVE),
            "debtors": sum(1 for s in students if s.status == StudentStatus.DEBTOR),
            "expelled": sum(1 for s in students if s.status == StudentStatus.EXPELLED),
            "grades": len(grades),
            "open_debts": len(open_debts),
            "avg_gpa": round(sum(gpas) / len(gpas), 2) if gpas else None,
        }
