"""Оцінювання результатів контролю — GoF Factory Method.

Предмет може завершуватися **іспитом** або **заліком**. Обидва типи контролю
переводять 100-бальну оцінку у шкалу ECTS однаково, але відрізняються
національною оцінкою: для іспиту — «відмінно/добре/задовільно/незадовільно»,
для заліку — «зараховано/не зараховано».

* ``Assessment`` — продукт (Product);
* ``ExamAssessment`` / ``CreditAssessment`` — конкретні продукти;
* ``AssessmentCreator.create_assessment()`` — фабричний метод (Creator);
* ``ExamAssessmentCreator`` / ``CreditAssessmentCreator`` — конкретні творці.

Додавання нового типу контролю (наприклад, диференційованого заліку) не
вимагає змін у коді сервісу оцінок — достатньо нових Product + Creator
та реєстрації у ``_CREATORS`` (принцип відкритості/закритості, OCP).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.domain.errors import ValidationFailed
from app.models.entities import AssessmentType

# Шкала ECTS: (нижня межа, літера)
ECTS_SCALE = ((90, "A"), (82, "B"), (74, "C"), (64, "D"), (60, "E"), (35, "FX"), (0, "F"))


def ects_letter(score: int) -> str:
    for lower, letter in ECTS_SCALE:
        if score >= lower:
            return letter
    return "F"


@dataclass(frozen=True)
class GradeResult:
    score: int
    ects: str
    national: str
    passed: bool


class Assessment(ABC):
    """Product: форма підсумкового контролю."""

    title: str = ""

    def __init__(self, pass_threshold: int = 60) -> None:
        self.pass_threshold = pass_threshold

    def evaluate(self, score: int) -> GradeResult:
        passed = score >= self.pass_threshold
        return GradeResult(score=score, ects=ects_letter(score),
                           national=self.national_grade(score, passed), passed=passed)

    @abstractmethod
    def national_grade(self, score: int, passed: bool) -> str:
        ...


class ExamAssessment(Assessment):
    title = "Іспит"

    def national_grade(self, score: int, passed: bool) -> str:
        if not passed:
            return "незадовільно"
        if score >= 90:
            return "відмінно"
        if score >= 74:
            return "добре"
        return "задовільно"


class CreditAssessment(Assessment):
    title = "Залік"

    def national_grade(self, score: int, passed: bool) -> str:
        return "зараховано" if passed else "не зараховано"


class AssessmentCreator(ABC):
    """Creator: містить фабричний метод та логіку, що використовує продукт."""

    def __init__(self, pass_threshold: int = 60) -> None:
        self.pass_threshold = pass_threshold

    @abstractmethod
    def create_assessment(self) -> Assessment:
        """Фабричний метод."""

    def evaluate(self, score: int) -> GradeResult:
        return self.create_assessment().evaluate(score)


class ExamAssessmentCreator(AssessmentCreator):
    def create_assessment(self) -> Assessment:
        return ExamAssessment(self.pass_threshold)


class CreditAssessmentCreator(AssessmentCreator):
    def create_assessment(self) -> Assessment:
        return CreditAssessment(self.pass_threshold)


_CREATORS = {
    AssessmentType.EXAM: ExamAssessmentCreator,
    AssessmentType.CREDIT: CreditAssessmentCreator,
}


def creator_for(assessment_type: AssessmentType, pass_threshold: int = 60) -> AssessmentCreator:
    try:
        return _CREATORS[AssessmentType(assessment_type)](pass_threshold)
    except (KeyError, ValueError):
        raise ValidationFailed(f"Невідомий тип контролю: {assessment_type}")
