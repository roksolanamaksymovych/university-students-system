"""Формування розкладу — GoF Builder (+ Director).

Пара розкладу має багато параметрів (доручення, день, номер пари, тип тижня,
аудиторія, вид заняття) і повинна пройти перевірку на конфлікти. Builder
дозволяє покроково описати пари через «текучий» інтерфейс, накопичити їх і
лише на кроці ``build()`` атомарно зберегти весь розклад:

    ScheduleBuilder(session) \
        .lesson(assignment).on(day=1, pair=2).in_room("301").kind("лекція").add() \
        .lesson(other).on(day=3, pair=1, week=WeekType.ODD).in_room("Лаб-2").add() \
        .build()

``ScheduleDirector`` знає «рецепт» автоматичної генерації розкладу групи
на семестр і керує будівельником.
"""
from dataclasses import dataclass
from typing import Iterable, List, Optional

from sqlalchemy.orm import Session

from app.domain.errors import Conflict, ValidationFailed
from app.models import ScheduleEntry, TeachingAssignment, WeekType
from app.repositories.repositories import AssignmentRepository, ScheduleRepository

DAYS = {1: "Понеділок", 2: "Вівторок", 3: "Середа", 4: "Четвер", 5: "П'ятниця"}
PAIRS = {1: "08:30–09:50", 2: "10:05–11:25", 3: "11:40–13:00", 4: "13:15–14:35", 5: "14:50–16:10", 6: "16:25–17:45"}
ROOMS = ("101", "205", "310", "412", "Лаб-1", "Лаб-2", "Лаб-3")


def _weeks_overlap(a: WeekType, b: WeekType) -> bool:
    return a == WeekType.ALL or b == WeekType.ALL or a == b


@dataclass
class _Draft:
    assignment: Optional[TeachingAssignment] = None
    day: Optional[int] = None
    pair: Optional[int] = None
    week: WeekType = WeekType.ALL
    room: Optional[str] = None
    lesson_type: str = "лекція"


class ScheduleBuilder:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ScheduleRepository(session)
        self._draft = _Draft()
        self._entries: List[ScheduleEntry] = []

    # ----- покрокове налаштування поточної пари -----
    def lesson(self, assignment: TeachingAssignment) -> "ScheduleBuilder":
        self._draft = _Draft(assignment=assignment)
        return self

    def on(self, day: int, pair: int, week: WeekType = WeekType.ALL) -> "ScheduleBuilder":
        if day not in DAYS or pair not in PAIRS:
            raise ValidationFailed("Некоректний день тижня або номер пари")
        self._draft.day, self._draft.pair, self._draft.week = day, pair, WeekType(week)
        return self

    def in_room(self, room: str) -> "ScheduleBuilder":
        self._draft.room = room.strip()
        return self

    def kind(self, lesson_type: str) -> "ScheduleBuilder":
        self._draft.lesson_type = lesson_type
        return self

    def add(self) -> "ScheduleBuilder":
        d = self._draft
        if d.assignment is None or d.day is None or d.pair is None or not d.room:
            raise ValidationFailed("Для пари потрібно вказати дисципліну, день, номер пари та аудиторію")
        conflict = self.find_conflict(d.assignment, d.day, d.pair, d.week, d.room)
        if conflict:
            raise Conflict(conflict)
        self._entries.append(ScheduleEntry(assignment=d.assignment, day_of_week=d.day, pair_number=d.pair,
                                           week_type=d.week, room=d.room, lesson_type=d.lesson_type))
        self._draft = _Draft()
        return self

    # ----- перевірка конфліктів -----
    def _occupied(self, day: int, pair: int, week: WeekType) -> Iterable[ScheduleEntry]:
        yield from self.repo.in_slot(day, pair, week)
        for e in self._entries:
            if e.day_of_week == day and e.pair_number == pair and _weeks_overlap(e.week_type, week):
                yield e

    def find_conflict(self, assignment: TeachingAssignment, day: int, pair: int,
                      week: WeekType, room: str) -> Optional[str]:
        slot = f"{DAYS[day]}, {pair}-а пара"
        for e in self._occupied(day, pair, week):
            other = e.assignment
            if other.group_id == assignment.group_id:
                return f"{slot}: група {assignment.group.name} вже має заняття «{other.subject.name}»"
            if other.teacher_id == assignment.teacher_id:
                return f"{slot}: викладач {assignment.teacher.full_name} зайнятий у групі {other.group.name}"
            if e.room == room:
                return f"{slot}: аудиторія {room} зайнята групою {other.group.name}"
        return None

    def is_free(self, assignment: TeachingAssignment, day: int, pair: int, room: str,
                week: WeekType = WeekType.ALL) -> bool:
        return self.find_conflict(assignment, day, pair, week, room) is None

    # ----- результат -----
    def build(self) -> List[ScheduleEntry]:
        for entry in self._entries:
            self.session.add(entry)
        self.session.flush()
        built, self._entries = self._entries, []
        return built


class ScheduleDirector:
    """Рецепт автоматичної генерації розкладу групи на семестр.

    Для кожної дисципліни розставляє ``pairs_per_week`` пар: перша — лекція,
    решта — практичні/лабораторні; пари однієї дисципліни розносяться на різні
    дні, заняття групи ущільнюються з першої пари; аудиторія — перша вільна.
    """

    MAX_PAIR = 4

    def __init__(self, builder: ScheduleBuilder) -> None:
        self.builder = builder

    def generate_for_group(self, group_id: int, semester: int, replace_existing: bool = True) -> List[ScheduleEntry]:
        session = self.builder.session
        assignments = AssignmentRepository(session).search(group_id=group_id, semester=semester)
        if not assignments:
            raise ValidationFailed("Для групи немає навчальних доручень у вибраному семестрі")
        if replace_existing:
            ScheduleRepository(session).delete_for_group(group_id)

        # найбільш навантажені дисципліни розставляємо першими
        for a in sorted(assignments, key=lambda x: -x.pairs_per_week):
            used_days: set = set()
            for n in range(a.pairs_per_week):
                kind = "лекція" if n == 0 else ("лабораторна" if a.subject.assessment_type == "exam" else "практика")
                placed = self._place(a, kind, used_days)
                if not placed:
                    raise Conflict(f"Не вдалося розмістити «{a.subject.name}»: недостатньо вільних слотів")
        return self.builder.build()

    def _place(self, a: TeachingAssignment, kind: str, used_days: set) -> bool:
        # спершу шукаємо в днях, де цієї дисципліни ще немає
        day_order = sorted(range(1, 6), key=lambda d: (d in used_days, d))
        for pair in range(1, self.MAX_PAIR + 1):
            for day in day_order:
                if day in used_days and len(used_days) < 5:
                    continue
                room = next((r for r in ROOMS if self.builder.is_free(a, day, pair, r)), None)
                if room:
                    self.builder.lesson(a).on(day, pair).in_room(room).kind(kind).add()
                    used_days.add(day)
                    return True
        return False
