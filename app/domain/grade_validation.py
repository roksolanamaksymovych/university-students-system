"""Перевірка оцінки перед збереженням — GoF Chain of Responsibility.

Кожен обробник перевіряє одне бізнес-правило і передає запит далі.
Ланцюг збирається у ``build_grade_validation_chain``; порядок та склад
перевірок можна змінювати, не чіпаючи самі обробники та сервіс оцінок (SRP, OCP).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional

from app.domain.errors import Conflict, ValidationFailed
from app.domain.student_state import StudentContext
from app.models.entities import Grade, Student, TeachingAssignment


@dataclass
class GradeRequest:
    student: Student
    assignment: TeachingAssignment
    score: int
    previous_attempts: List[Grade] = field(default_factory=list)
    max_attempts: int = 3


class GradeValidator(ABC):
    def __init__(self) -> None:
        self._next: Optional["GradeValidator"] = None

    def set_next(self, handler: "GradeValidator") -> "GradeValidator":
        self._next = handler
        return handler  # дозволяє будувати ланцюг: a.set_next(b).set_next(c)

    def handle(self, request: GradeRequest) -> None:
        self.check(request)
        if self._next is not None:
            self._next.handle(request)

    @abstractmethod
    def check(self, request: GradeRequest) -> None:
        ...


class ScoreRangeValidator(GradeValidator):
    def check(self, request: GradeRequest) -> None:
        if not 0 <= request.score <= 100:
            raise ValidationFailed("Бал має бути в межах від 0 до 100")


class StudentStatusValidator(GradeValidator):
    def check(self, request: GradeRequest) -> None:
        if not StudentContext(request.student).can_receive_grades():
            raise Conflict(f"Студент {request.student.full_name} відрахований — оцінку виставити не можна")


class GroupMembershipValidator(GradeValidator):
    def check(self, request: GradeRequest) -> None:
        if request.student.group_id != request.assignment.group_id:
            raise ValidationFailed("Студент не навчається в групі, якій викладається ця дисципліна")


class AlreadyPassedValidator(GradeValidator):
    def check(self, request: GradeRequest) -> None:
        if any(g.passed for g in request.previous_attempts):
            raise Conflict("Дисципліну вже складено — повторне оцінювання заборонене")


class AttemptLimitValidator(GradeValidator):
    def check(self, request: GradeRequest) -> None:
        if len(request.previous_attempts) >= request.max_attempts:
            raise Conflict(
                f"Вичерпано ліміт спроб ({request.max_attempts}). "
                "Питання вирішується деканатом (відрахування або повторний курс)"
            )


def build_grade_validation_chain() -> GradeValidator:
    head = ScoreRangeValidator()
    (head.set_next(StudentStatusValidator())
         .set_next(GroupMembershipValidator())
         .set_next(AlreadyPassedValidator())
         .set_next(AttemptLimitValidator()))
    return head
