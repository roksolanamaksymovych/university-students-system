"""Конкретні репозиторії сутностей."""
from typing import List, Optional

from sqlalchemy import func, or_, select

from app.models import (
    AcademicDebt, DebtStatus, Faculty, Grade, Group, Notification, ScheduleEntry,
    Specialty, Student, StudentStatus, Subject, SystemSetting, Teacher,
    TeachingAssignment, User, WeekType,
)
from app.repositories.base import Repository


class FacultyRepository(Repository[Faculty]):
    model, entity_title = Faculty, "Факультет"


class SpecialtyRepository(Repository[Specialty]):
    model, entity_title = Specialty, "Спеціальність"


class GroupRepository(Repository[Group]):
    model, entity_title = Group, "Групу"

    def list(self) -> List[Group]:
        return list(self.session.scalars(select(Group).order_by(Group.course, Group.name)))


class TeacherRepository(Repository[Teacher]):
    model, entity_title = Teacher, "Викладача"

    def list(self) -> List[Teacher]:
        return list(self.session.scalars(select(Teacher).order_by(Teacher.last_name)))


class SubjectRepository(Repository[Subject]):
    model, entity_title = Subject, "Предмет"

    def list(self) -> List[Subject]:
        return list(self.session.scalars(select(Subject).order_by(Subject.name)))


class StudentRepository(Repository[Student]):
    model, entity_title = Student, "Студента"

    def search(self, *, faculty_id: Optional[int] = None, specialty_id: Optional[int] = None,
               group_id: Optional[int] = None, course: Optional[int] = None,
               status: Optional[StudentStatus] = None, q: Optional[str] = None) -> List[Student]:
        stmt = select(Student).join(Group).join(Specialty)
        if faculty_id:
            stmt = stmt.where(Specialty.faculty_id == faculty_id)
        if specialty_id:
            stmt = stmt.where(Group.specialty_id == specialty_id)
        if group_id:
            stmt = stmt.where(Student.group_id == group_id)
        if course:
            stmt = stmt.where(Group.course == course)
        if status:
            stmt = stmt.where(Student.status == status)
        if q:
            like = f"%{q}%"
            stmt = stmt.where(or_(Student.last_name.ilike(like), Student.first_name.ilike(like),
                                  Student.record_book.ilike(like)))
        return list(self.session.scalars(stmt.order_by(Group.name, Student.last_name)))

    def by_group(self, group_id: int) -> List[Student]:
        return self.search(group_id=group_id)


class AssignmentRepository(Repository[TeachingAssignment]):
    model, entity_title = TeachingAssignment, "Навчальне доручення"

    def search(self, *, teacher_id: Optional[int] = None, group_id: Optional[int] = None,
               semester: Optional[int] = None) -> List[TeachingAssignment]:
        stmt = select(TeachingAssignment).join(Group)
        if teacher_id:
            stmt = stmt.where(TeachingAssignment.teacher_id == teacher_id)
        if group_id:
            stmt = stmt.where(TeachingAssignment.group_id == group_id)
        if semester:
            stmt = stmt.where(TeachingAssignment.semester == semester)
        return list(self.session.scalars(stmt.order_by(Group.name, TeachingAssignment.semester)))


class GradeRepository(Repository[Grade]):
    model, entity_title = Grade, "Оцінку"

    def attempts(self, student_id: int, assignment_id: int) -> List[Grade]:
        stmt = (select(Grade).where(Grade.student_id == student_id, Grade.assignment_id == assignment_id)
                .order_by(Grade.attempt))
        return list(self.session.scalars(stmt))

    def by_student(self, student_id: int) -> List[Grade]:
        stmt = (select(Grade).join(TeachingAssignment).where(Grade.student_id == student_id)
                .order_by(TeachingAssignment.semester, Grade.assignment_id, Grade.attempt))
        return list(self.session.scalars(stmt))

    def by_assignment(self, assignment_id: int) -> List[Grade]:
        stmt = select(Grade).where(Grade.assignment_id == assignment_id).order_by(Grade.student_id, Grade.attempt)
        return list(self.session.scalars(stmt))

    def all(self) -> List[Grade]:
        return list(self.session.scalars(select(Grade)))


class DebtRepository(Repository[AcademicDebt]):
    model, entity_title = AcademicDebt, "Заборгованість"

    def open_debt(self, student_id: int, assignment_id: int) -> Optional[AcademicDebt]:
        stmt = select(AcademicDebt).where(
            AcademicDebt.student_id == student_id, AcademicDebt.assignment_id == assignment_id,
            AcademicDebt.status == DebtStatus.OPEN)
        return self.session.scalars(stmt).first()

    def count_open(self, student_id: int) -> int:
        stmt = select(func.count(AcademicDebt.id)).where(
            AcademicDebt.student_id == student_id, AcademicDebt.status == DebtStatus.OPEN)
        return self.session.scalar(stmt) or 0

    def search(self, *, student_id: Optional[int] = None, status: Optional[DebtStatus] = None) -> List[AcademicDebt]:
        stmt = select(AcademicDebt)
        if student_id:
            stmt = stmt.where(AcademicDebt.student_id == student_id)
        if status:
            stmt = stmt.where(AcademicDebt.status == status)
        return list(self.session.scalars(stmt.order_by(AcademicDebt.opened_on.desc(), AcademicDebt.id)))


class ScheduleRepository(Repository[ScheduleEntry]):
    model, entity_title = ScheduleEntry, "Пару"

    def _ordered(self, stmt):
        return list(self.session.scalars(stmt.order_by(ScheduleEntry.day_of_week, ScheduleEntry.pair_number)))

    def by_group(self, group_id: int) -> List[ScheduleEntry]:
        return self._ordered(select(ScheduleEntry).join(TeachingAssignment)
                             .where(TeachingAssignment.group_id == group_id))

    def by_teacher(self, teacher_id: int) -> List[ScheduleEntry]:
        return self._ordered(select(ScheduleEntry).join(TeachingAssignment)
                             .where(TeachingAssignment.teacher_id == teacher_id))

    def in_slot(self, day: int, pair: int, week_type: WeekType) -> List[ScheduleEntry]:
        """Пари, що перетинаються зі слотом (тиждень «all» перетинається з будь-яким)."""
        weeks = [WeekType.ALL, WeekType.ODD, WeekType.EVEN] if week_type == WeekType.ALL else [WeekType.ALL, week_type]
        stmt = select(ScheduleEntry).where(ScheduleEntry.day_of_week == day, ScheduleEntry.pair_number == pair,
                                           ScheduleEntry.week_type.in_(weeks))
        return list(self.session.scalars(stmt))

    def delete_for_group(self, group_id: int) -> None:
        for entry in self.by_group(group_id):
            self.session.delete(entry)
        self.session.flush()


class UserRepository(Repository[User]):
    model, entity_title = User, "Користувача"

    def by_username(self, username: str) -> Optional[User]:
        return self.session.scalars(select(User).where(User.username == username)).first()


class NotificationRepository(Repository[Notification]):
    model, entity_title = Notification, "Сповіщення"

    def for_student(self, student_id: int) -> List[Notification]:
        stmt = (select(Notification).where(Notification.student_id == student_id)
                .order_by(Notification.created_at.desc(), Notification.id.desc()))
        return list(self.session.scalars(stmt))


class SettingRepository(Repository[SystemSetting]):
    model, entity_title = SystemSetting, "Налаштування"
