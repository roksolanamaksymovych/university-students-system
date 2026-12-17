"""Сервіс розкладу: ручне додавання пар та автогенерація через Builder/Director."""
from typing import List

from sqlalchemy.orm import Session

from app import schemas
from app.events.bus import EventBus
from app.events.events import DataChanged
from app.models import ScheduleEntry
from app.repositories.repositories import AssignmentRepository, ScheduleRepository
from app.schedule.builder import ScheduleBuilder, ScheduleDirector


class ScheduleService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ScheduleRepository(session)
        self.assignments = AssignmentRepository(session)

    def by_group(self, group_id: int) -> List[ScheduleEntry]:
        return self.repo.by_group(group_id)

    def by_teacher(self, teacher_id: int) -> List[ScheduleEntry]:
        return self.repo.by_teacher(teacher_id)

    def add(self, data: schemas.ScheduleEntryIn) -> ScheduleEntry:
        assignment = self.assignments.get_or_404(data.assignment_id)
        entry, = (ScheduleBuilder(self.session)
                  .lesson(assignment).on(data.day_of_week, data.pair_number, data.week_type)
                  .in_room(data.room).kind(data.lesson_type).add()
                  .build())
        EventBus().publish(DataChanged("schedule"))
        return entry

    def delete(self, entry_id: int) -> None:
        self.repo.delete(self.repo.get_or_404(entry_id))

    def generate(self, data: schemas.AutoScheduleIn) -> List[ScheduleEntry]:
        director = ScheduleDirector(ScheduleBuilder(self.session))
        return director.generate_for_group(data.group_id, data.semester, data.replace_existing)
