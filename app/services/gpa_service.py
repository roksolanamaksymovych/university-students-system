"""Перерахунок середнього балу студента (використовує Strategy з app.domain.gpa)."""
from typing import Dict, Optional

from sqlalchemy.orm import Session

from app.domain.gpa import GpaCalculator, ScoredSubject
from app.models import Grade, Student
from app.repositories.repositories import GradeRepository
from app.services.settings_service import SettingsService


class GpaService:
    def __init__(self, session: Session) -> None:
        self.grades = GradeRepository(session)
        self.settings = SettingsService(session)

    def calculator(self) -> GpaCalculator:
        return GpaCalculator.by_code(self.settings.get("gpa_strategy"))

    def final_grades(self, student_id: int) -> Dict[int, Grade]:
        """Остання спроба по кожній дисципліні — саме вона враховується в середньому балі."""
        latest: Dict[int, Grade] = {}
        for grade in self.grades.by_student(student_id):
            current = latest.get(grade.assignment_id)
            if current is None or grade.attempt > current.attempt:
                latest[grade.assignment_id] = grade
        return latest

    def calculate(self, student_id: int) -> Optional[float]:
        items = [ScoredSubject(g.score, g.assignment.subject.credits)
                 for g in self.final_grades(student_id).values()]
        return self.calculator().calculate(items)

    def recalculate(self, student: Student) -> Optional[float]:
        student.gpa = self.calculate(student.id)
        return student.gpa
