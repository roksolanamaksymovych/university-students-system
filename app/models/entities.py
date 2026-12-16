"""Сутності предметної області «Облік студентів у ВНЗ».

Ієрархія навчальної структури: Faculty → Specialty → Group → Student.
Навантаження: TeachingAssignment пов'язує Teacher, Subject та Group у семестрі.
Результати: Grade (оцінка) та AcademicDebt (заборгованість).
"""
import enum
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Role(str, enum.Enum):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"


class AssessmentType(str, enum.Enum):
    EXAM = "exam"      # іспит
    CREDIT = "credit"  # залік


class StudentStatus(str, enum.Enum):
    ACTIVE = "active"      # навчається
    DEBTOR = "debtor"      # має академічні заборгованості
    EXPELLED = "expelled"  # відрахований


class DebtStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"


class WeekType(str, enum.Enum):
    ALL = "all"    # щотижня
    ODD = "odd"    # чисельник
    EVEN = "even"  # знаменник


class Faculty(Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)

    specialties: Mapped[List["Specialty"]] = relationship(back_populates="faculty")


class Specialty(Base):
    __tablename__ = "specialties"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20))  # напр. "121"
    name: Mapped[str] = mapped_column(String(200))
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculties.id"))

    faculty: Mapped[Faculty] = relationship(back_populates="specialties")
    groups: Mapped[List["Group"]] = relationship(back_populates="specialty")


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True)  # напр. "ПЗ-31"
    course: Mapped[int] = mapped_column(Integer)                 # 1..6
    specialty_id: Mapped[int] = mapped_column(ForeignKey("specialties.id"))

    specialty: Mapped[Specialty] = relationship(back_populates="groups")
    students: Mapped[List["Student"]] = relationship(back_populates="group")


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    last_name: Mapped[str] = mapped_column(String(100))
    first_name: Mapped[str] = mapped_column(String(100))
    middle_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    record_book: Mapped[str] = mapped_column(String(20), unique=True)  # № залікової книжки
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    status: Mapped[StudentStatus] = mapped_column(Enum(StudentStatus), default=StudentStatus.ACTIVE)
    gpa: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # кешований середній бал

    group: Mapped[Group] = relationship(back_populates="students")
    grades: Mapped[List["Grade"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    debts: Mapped[List["AcademicDebt"]] = relationship(back_populates="student", cascade="all, delete-orphan")

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)


class Teacher(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(primary_key=True)
    last_name: Mapped[str] = mapped_column(String(100))
    first_name: Mapped[str] = mapped_column(String(100))
    middle_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    position: Mapped[str] = mapped_column(String(100))     # посада: доцент, професор...
    department: Mapped[str] = mapped_column(String(200))   # кафедра
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    assignments: Mapped[List["TeachingAssignment"]] = relationship(back_populates="teacher")

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    credits: Mapped[float] = mapped_column(Float)          # кредити ЄКТС
    hours: Mapped[int] = mapped_column(Integer)
    assessment_type: Mapped[AssessmentType] = mapped_column(Enum(AssessmentType))

    assignments: Mapped[List["TeachingAssignment"]] = relationship(back_populates="subject")


class TeachingAssignment(Base):
    """Навчальне доручення: викладач веде предмет у групі в певному семестрі."""

    __tablename__ = "teaching_assignments"
    __table_args__ = (UniqueConstraint("subject_id", "group_id", "semester"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    semester: Mapped[int] = mapped_column(Integer)       # 1..12
    pairs_per_week: Mapped[int] = mapped_column(Integer, default=2)

    subject: Mapped[Subject] = relationship(back_populates="assignments")
    teacher: Mapped[Teacher] = relationship(back_populates="assignments")
    group: Mapped[Group] = relationship()
    grades: Mapped[List["Grade"]] = relationship(back_populates="assignment")


class Grade(Base):
    __tablename__ = "grades"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    assignment_id: Mapped[int] = mapped_column(ForeignKey("teaching_assignments.id"))
    score: Mapped[int] = mapped_column(Integer)                 # 0..100
    ects: Mapped[str] = mapped_column(String(2))                # A..F
    national: Mapped[str] = mapped_column(String(30))           # «відмінно», «зараховано»...
    passed: Mapped[bool] = mapped_column(default=False)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    graded_on: Mapped[date] = mapped_column(Date, default=date.today)

    student: Mapped[Student] = relationship(back_populates="grades")
    assignment: Mapped[TeachingAssignment] = relationship(back_populates="grades")


class AcademicDebt(Base):
    __tablename__ = "academic_debts"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    assignment_id: Mapped[int] = mapped_column(ForeignKey("teaching_assignments.id"))
    status: Mapped[DebtStatus] = mapped_column(Enum(DebtStatus), default=DebtStatus.OPEN)
    opened_on: Mapped[date] = mapped_column(Date, default=date.today)
    closed_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    student: Mapped[Student] = relationship(back_populates="debts")
    assignment: Mapped[TeachingAssignment] = relationship()


class ScheduleEntry(Base):
    __tablename__ = "schedule_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("teaching_assignments.id", ondelete="CASCADE"))
    day_of_week: Mapped[int] = mapped_column(Integer)    # 1 = понеділок … 5 = п'ятниця
    pair_number: Mapped[int] = mapped_column(Integer)    # 1..6
    week_type: Mapped[WeekType] = mapped_column(Enum(WeekType), default=WeekType.ALL)
    room: Mapped[str] = mapped_column(String(20))
    lesson_type: Mapped[str] = mapped_column(String(20), default="лекція")

    assignment: Mapped[TeachingAssignment] = relationship()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(Enum(Role))
    student_id: Mapped[Optional[int]] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=True)
    teacher_id: Mapped[Optional[int]] = mapped_column(ForeignKey("teachers.id", ondelete="CASCADE"), nullable=True)

    student: Mapped[Optional[Student]] = relationship()
    teacher: Mapped[Optional[Teacher]] = relationship()


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    is_read: Mapped[bool] = mapped_column(default=False)


class SystemSetting(Base):
    """Налаштування, які адміністратор змінює в адмін-панелі (ключ → значення)."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
