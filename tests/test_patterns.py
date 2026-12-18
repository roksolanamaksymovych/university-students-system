"""Модульні тести GoF-патернів (без HTTP)."""
import pytest

from app.core.config import AppConfig
from app.core.database import Database
from app.domain.assessment import CreditAssessment, ExamAssessment, creator_for, ects_letter
from app.domain.errors import Conflict, ValidationFailed
from app.domain.gpa import ArithmeticMeanStrategy, CreditWeightedStrategy, GpaCalculator, ScoredSubject
from app.domain.grade_validation import GradeRequest, build_grade_validation_chain
from app.domain.student_state import StudentContext
from app.events.bus import DomainEvent, EventBus, EventListener
from app.models import Grade, Student, StudentStatus, TeachingAssignment
from app.reports.decorators import CachedReport, ReportCache
from app.reports.exporters import exporter_for
from app.reports.factory import ReportFactory
from app.schedule.builder import ScheduleBuilder


def test_singleton():
    assert AppConfig() is AppConfig()
    assert Database() is Database()
    assert EventBus() is EventBus()


@pytest.mark.parametrize("score,letter", [(100, "A"), (90, "A"), (85, "B"), (75, "C"), (65, "D"), (60, "E"), (40, "FX"), (10, "F")])
def test_ects_scale(score, letter):
    assert ects_letter(score) == letter


def test_factory_method_creates_right_assessment():
    assert isinstance(creator_for("exam").create_assessment(), ExamAssessment)
    assert isinstance(creator_for("credit").create_assessment(), CreditAssessment)
    assert creator_for("exam").evaluate(91).national == "відмінно"
    assert creator_for("credit").evaluate(59).national == "не зараховано"
    assert creator_for("exam", pass_threshold=70).evaluate(65).passed is False
    with pytest.raises(ValidationFailed):
        creator_for("oral")


def test_gpa_strategies():
    items = [ScoredSubject(90, 6), ScoredSubject(60, 2)]
    assert ArithmeticMeanStrategy().calculate(items) == 75.0
    assert CreditWeightedStrategy().calculate(items) == 82.5
    assert GpaCalculator.by_code("unknown").strategy.code == "arithmetic"
    assert GpaCalculator.by_code("weighted").calculate([]) is None


def test_state_transitions():
    s = Student(status=StudentStatus.ACTIVE)
    ctx = StudentContext(s)
    ctx.on_debt_opened()
    assert s.status == StudentStatus.DEBTOR
    ctx.on_debts_cleared()
    assert s.status == StudentStatus.ACTIVE
    ctx.expel()
    assert s.status == StudentStatus.EXPELLED and not ctx.can_receive_grades()
    with pytest.raises(Conflict):
        ctx.expel()
    StudentContext(s, open_debts_count=2).reinstate()
    assert s.status == StudentStatus.DEBTOR


def _request(score=70, status=StudentStatus.ACTIVE, same_group=True, attempts=()):
    student = Student(last_name="Тест", first_name="Т", status=status, group_id=1)
    assignment = TeachingAssignment(group_id=1 if same_group else 2)
    return GradeRequest(student=student, assignment=assignment, score=score,
                        previous_attempts=[Grade(passed=p) for p in attempts], max_attempts=3)


@pytest.mark.parametrize("kwargs,error", [
    ({"score": 101}, ValidationFailed),
    ({"status": StudentStatus.EXPELLED}, Conflict),
    ({"same_group": False}, ValidationFailed),
    ({"attempts": (False, True)}, Conflict),
    ({"attempts": (False, False, False)}, Conflict),
])
def test_validation_chain_rejects(kwargs, error):
    with pytest.raises(error):
        build_grade_validation_chain().handle(_request(**kwargs))


def test_validation_chain_accepts_valid_retake():
    build_grade_validation_chain().handle(_request(attempts=(False,)))


def test_observer_notifies_subscribers():
    received = []

    class Ping(DomainEvent):
        pass

    class Listener(EventListener):
        def handle(self, event):
            received.append(event)

    bus, listener = EventBus(), Listener()
    bus.subscribe(Ping, listener)
    bus.publish(Ping())
    bus.unsubscribe(Ping, listener)
    bus.publish(Ping())
    assert len(received) == 1


def test_report_factory_decorators_and_cache(session):
    ReportCache().clear()
    report = ReportFactory.create("group-performance")
    first = report.generate(session, {})
    second = report.generate(session, {})
    assert first.summary["Джерело даних"] == "БД"
    assert second.summary["Джерело даних"] == "кеш"
    assert "Час формування, мс" in second.summary
    assert first.rows == second.rows


def test_adapter_exports_csv_and_json(session):
    data = ReportFactory.create("academic-debts", cached=False).generate(session, {"status": "all"})
    csv_file = exporter_for("csv").export(data)
    assert csv_file.extension == "csv" and "Студент" in csv_file.content.decode("utf-8-sig")
    assert exporter_for("json").export(data).media_type == "application/json"


def test_builder_detects_conflicts(session):
    from app.repositories.repositories import ScheduleRepository
    entry = ScheduleRepository(session).list()[0]
    builder = ScheduleBuilder(session)
    with pytest.raises(Conflict):
        builder.lesson(entry.assignment).on(entry.day_of_week, entry.pair_number).in_room("999").add()
