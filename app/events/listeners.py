"""Підписники (Observers) доменних подій."""
from datetime import date

from app.domain.student_state import StudentContext, status_title
from app.events.bus import DomainEvent, EventBus, EventListener
from app.events.events import DebtClosed, DebtOpened, GradeRecorded, StudentStatusChanged
from app.models import AcademicDebt, DebtStatus, Notification
from app.repositories.repositories import DebtRepository
from app.services.gpa_service import GpaService


class DebtTracker(EventListener):
    """Відкриває/закриває академічні заборгованості та змінює стан студента (State)."""

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus

    def handle(self, event: DomainEvent) -> None:
        assert isinstance(event, GradeRecorded)
        session, grade = event.session, event.grade
        debts = DebtRepository(session)
        student = grade.student
        old_status = student.status
        existing = debts.open_debt(student.id, grade.assignment_id)

        if not grade.passed and existing is None:
            debt = debts.add(AcademicDebt(student_id=student.id, assignment_id=grade.assignment_id,
                                          opened_on=grade.graded_on))
            StudentContext(student, debts.count_open(student.id)).on_debt_opened()
            self.bus.publish(DebtOpened(session, debt))
        elif grade.passed and existing is not None:
            existing.status = DebtStatus.CLOSED
            existing.closed_on = grade.graded_on or date.today()
            session.flush()
            remaining = debts.count_open(student.id)
            if remaining == 0:
                StudentContext(student, 0).on_debts_cleared()
            self.bus.publish(DebtClosed(session, existing))

        if student.status != old_status:
            self.bus.publish(StudentStatusChanged(session, student, old_status, student.status))


class GpaRecalculator(EventListener):
    def handle(self, event: DomainEvent) -> None:
        assert isinstance(event, GradeRecorded)
        GpaService(event.session).recalculate(event.grade.student)


class StudentNotifier(EventListener):
    """Створює сповіщення в кабінеті студента."""

    def handle(self, event: DomainEvent) -> None:
        if isinstance(event, GradeRecorded):
            g = event.grade
            self._notify(event.session, g.student_id,
                         f"Виставлено оцінку з дисципліни «{g.assignment.subject.name}»: "
                         f"{g.score} ({g.ects}, {g.national}), спроба №{g.attempt}.")
        elif isinstance(event, DebtOpened):
            d = event.debt
            self._notify(event.session, d.student_id,
                         f"Відкрито академічну заборгованість з дисципліни «{d.assignment.subject.name}». "
                         "Зверніться до викладача щодо перескладання.")
        elif isinstance(event, DebtClosed):
            d = event.debt
            self._notify(event.session, d.student_id,
                         f"Заборгованість з дисципліни «{d.assignment.subject.name}» закрито.")
        elif isinstance(event, StudentStatusChanged):
            self._notify(event.session, event.student.id,
                         f"Ваш статус змінено: «{status_title(event.new_status)}».")

    @staticmethod
    def _notify(session, student_id: int, message: str) -> None:
        session.add(Notification(student_id=student_id, message=message))


def register_listeners(bus: EventBus) -> EventBus:
    """Підписує всіх слухачів. Порядок важливий: спершу облік боргів, потім бал і сповіщення."""
    bus.clear()
    notifier = StudentNotifier()
    bus.subscribe(GradeRecorded, DebtTracker(bus))
    bus.subscribe(GradeRecorded, GpaRecalculator())
    bus.subscribe(GradeRecorded, notifier)
    bus.subscribe(DebtOpened, notifier)
    bus.subscribe(DebtClosed, notifier)
    bus.subscribe(StudentStatusChanged, notifier)
    register_report_cache_invalidation(bus)
    return bus


def register_report_cache_invalidation(bus: EventBus) -> None:
    """Кеш звітів скидається після будь-якої зміни даних."""
    from app.events.events import DataChanged
    from app.reports.decorators import ReportCacheInvalidator

    invalidator = ReportCacheInvalidator()
    for event_type in (GradeRecorded, DebtOpened, DebtClosed, StudentStatusChanged, DataChanged):
        bus.subscribe(event_type, invalidator)
