"""Статус студента — GoF State.

Поведінка студента залежить від його стану:

* ``ActiveState`` (навчається) — можна виставляти оцінки; поява боргу → Debtor;
* ``DebtorState`` (боржник) — можна виставляти оцінки (перескладання);
  закриття всіх боргів → Active;
* ``ExpelledState`` (відрахований) — оцінки виставляти не можна; лише поновлення.

Замість розгалужених ``if status == ...`` у сервісах кожен стан сам вирішує,
які переходи допустимі. ``StudentContext`` — контекст патерна, що обгортає
ORM-сутність і зберігає поточний стан у полі ``Student.status``.
"""
from abc import ABC, abstractmethod
from typing import Dict, Type

from app.domain.errors import Conflict
from app.models.entities import Student, StudentStatus


class StudentState(ABC):
    status: StudentStatus
    title: str

    def __init__(self, context: "StudentContext") -> None:
        self.context = context

    @abstractmethod
    def can_receive_grades(self) -> bool:
        ...

    def on_debt_opened(self) -> None:
        """За замовчуванням — нічого не змінюється."""

    def on_debts_cleared(self) -> None:
        """За замовчуванням — нічого не змінюється."""

    def expel(self) -> None:
        self.context.transition_to(ExpelledState)

    def reinstate(self) -> None:
        raise Conflict(f"Студента зі статусом «{self.title}» не можна поновити")


class ActiveState(StudentState):
    status = StudentStatus.ACTIVE
    title = "навчається"

    def can_receive_grades(self) -> bool:
        return True

    def on_debt_opened(self) -> None:
        self.context.transition_to(DebtorState)


class DebtorState(StudentState):
    status = StudentStatus.DEBTOR
    title = "має заборгованості"

    def can_receive_grades(self) -> bool:
        return True

    def on_debts_cleared(self) -> None:
        self.context.transition_to(ActiveState)


class ExpelledState(StudentState):
    status = StudentStatus.EXPELLED
    title = "відрахований"

    def can_receive_grades(self) -> bool:
        return False

    def expel(self) -> None:
        raise Conflict("Студента вже відраховано")

    def reinstate(self) -> None:
        has_debts = self.context.open_debts_count > 0
        self.context.transition_to(DebtorState if has_debts else ActiveState)


_STATES: Dict[StudentStatus, Type[StudentState]] = {
    StudentStatus.ACTIVE: ActiveState,
    StudentStatus.DEBTOR: DebtorState,
    StudentStatus.EXPELLED: ExpelledState,
}


class StudentContext:
    def __init__(self, student: Student, open_debts_count: int = 0) -> None:
        self.student = student
        self.open_debts_count = open_debts_count
        self._state = _STATES[StudentStatus(student.status or StudentStatus.ACTIVE)](self)

    @property
    def state(self) -> StudentState:
        return self._state

    def transition_to(self, state_cls: Type[StudentState]) -> None:
        self._state = state_cls(self)
        self.student.status = state_cls.status

    # делегування поточному стану
    def can_receive_grades(self) -> bool:
        return self._state.can_receive_grades()

    def on_debt_opened(self) -> None:
        self._state.on_debt_opened()

    def on_debts_cleared(self) -> None:
        self._state.on_debts_cleared()

    def expel(self) -> None:
        self._state.expel()

    def reinstate(self) -> None:
        self._state.reinstate()


def status_title(status: StudentStatus) -> str:
    return _STATES[StudentStatus(status)].title
