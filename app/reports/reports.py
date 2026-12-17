"""Конкретні звіти системи (реалізації кроків Template Method)."""
from collections import defaultdict
from datetime import date
from statistics import mean
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AcademicDebt, DebtStatus, Grade, Group, Specialty, Student, StudentStatus, TeachingAssignment,
)
from app.reports.base import Params, Report
from app.services.settings_service import SettingsService


def _avg(values: Iterable[float]) -> Optional[float]:
    values = list(values)
    return round(mean(values), 2) if values else None


def _pct(part: int, whole: int) -> Optional[float]:
    return round(100 * part / whole, 1) if whole else None


def final_grades(grades: Iterable[Grade]) -> List[Grade]:
    """Остання спроба студента з кожної дисципліни."""
    latest: Dict[tuple, Grade] = {}
    for g in grades:
        key = (g.student_id, g.assignment_id)
        if key not in latest or g.attempt > latest[key].attempt:
            latest[key] = g
    return list(latest.values())


class _PerformanceReport(Report):
    """Спільні кроки для звітів успішності (за групами / за курсами)."""

    group_key = "group"
    columns = (
        ("name", ""), ("students", "Студентів"), ("avg_score", "Середній бал"),
        ("avg_gpa", "Середній рейтинг"), ("pass_rate", "Абсолютна успішність, %"),
        ("quality", "Якісна успішність, %"), ("excellent", "Відмінників"), ("debtors", "Боржників"),
    )

    def collect(self, session: Session, params: Params) -> Any:
        stmt = select(Student).join(Group).join(Specialty)
        if params.get("faculty_id"):
            stmt = stmt.where(Specialty.faculty_id == int(params["faculty_id"]))
        if params.get("course"):
            stmt = stmt.where(Group.course == int(params["course"]))
        if params.get("semester"):
            semester = int(params["semester"])
        else:
            semester = None
        students = [s for s in session.scalars(stmt) if s.status != StudentStatus.EXPELLED]
        grades = []
        for s in students:
            grades.extend(g for g in s.grades if semester is None or g.assignment.semester == semester)
        return students, final_grades(grades)

    def key_of(self, student: Student) -> str:
        raise NotImplementedError

    def build_rows(self, raw: Any, params: Params) -> List[Dict[str, Any]]:
        students, grades = raw
        by_key_students: Dict[str, List[Student]] = defaultdict(list)
        for s in students:
            by_key_students[self.key_of(s)].append(s)
        grades_by_student: Dict[int, List[Grade]] = defaultdict(list)
        for g in grades:
            grades_by_student[g.student_id].append(g)

        rows = []
        for key, members in by_key_students.items():
            member_grades = [g for s in members for g in grades_by_student[s.id]]
            rows.append({
                "name": key,
                "students": len(members),
                "avg_score": _avg(g.score for g in member_grades),
                "avg_gpa": _avg(s.gpa for s in members if s.gpa is not None),
                "pass_rate": _pct(sum(g.passed for g in member_grades), len(member_grades)),
                "quality": _pct(sum(g.score >= 74 for g in member_grades), len(member_grades)),
                "excellent": sum(1 for s in members if s.gpa is not None and s.gpa >= 90),
                "debtors": sum(1 for s in members if s.status == StudentStatus.DEBTOR),
            })
        return rows

    def summarize(self, rows: List[Dict[str, Any]], raw: Any) -> Dict[str, Any]:
        students, grades = raw
        return {
            "Студентів у вибірці": len(students),
            "Підсумкових оцінок": len(grades),
            "Середній бал": _avg(g.score for g in grades),
            "Абсолютна успішність, %": _pct(sum(g.passed for g in grades), len(grades)),
            "Якісна успішність, %": _pct(sum(g.score >= 74 for g in grades), len(grades)),
        }


class GroupPerformanceReport(_PerformanceReport):
    code = "group-performance"
    title = "Успішність студентів за групами"
    columns = (("name", "Група"),) + _PerformanceReport.columns[1:] + (("course", "Курс"),)

    def key_of(self, student: Student) -> str:
        return student.group.name

    def build_rows(self, raw: Any, params: Params) -> List[Dict[str, Any]]:
        students, _ = raw
        course_by_group = {s.group.name: s.group.course for s in students}
        rows = super().build_rows(raw, params)
        for r in rows:
            r["course"] = course_by_group[r["name"]]
        return rows

    def sort_rows(self, rows):
        return sorted(rows, key=lambda r: (r["course"], r["name"]))


class CoursePerformanceReport(_PerformanceReport):
    code = "course-performance"
    title = "Успішність студентів за курсами"
    columns = (("name", "Курс"),) + _PerformanceReport.columns[1:]

    def key_of(self, student: Student) -> str:
        return f"{student.group.course} курс"

    def sort_rows(self, rows):
        return sorted(rows, key=lambda r: r["name"])


class TeacherStatisticsReport(Report):
    code = "teacher-statistics"
    title = "Статистика по викладачах (середні оцінки студентів)"
    columns = (
        ("teacher", "Викладач"), ("department", "Кафедра"), ("subjects", "Дисциплін"),
        ("groups", "Груп"), ("grades", "Оцінок"), ("avg_score", "Середній бал студентів"),
        ("pass_rate", "Складають з 1-ї спроби, %"), ("distribution", "Розподіл ECTS"),
    )

    def collect(self, session: Session, params: Params) -> Any:
        stmt = select(TeachingAssignment)
        if params.get("semester"):
            stmt = stmt.where(TeachingAssignment.semester == int(params["semester"]))
        return list(session.scalars(stmt))

    def build_rows(self, raw: Any, params: Params) -> List[Dict[str, Any]]:
        by_teacher: Dict[int, List[TeachingAssignment]] = defaultdict(list)
        for a in raw:
            by_teacher[a.teacher_id].append(a)
        rows = []
        for assignments in by_teacher.values():
            teacher = assignments[0].teacher
            grades = [g for a in assignments for g in a.grades]
            finals = final_grades(grades)
            first = [g for g in grades if g.attempt == 1]
            dist: Dict[str, int] = defaultdict(int)
            for g in finals:
                dist[g.ects] += 1
            rows.append({
                "teacher": teacher.full_name,
                "department": teacher.department,
                "subjects": len({a.subject_id for a in assignments}),
                "groups": len({a.group_id for a in assignments}),
                "grades": len(grades),
                "avg_score": _avg(g.score for g in finals),
                "pass_rate": _pct(sum(g.passed for g in first), len(first)),
                "distribution": " ".join(f"{k}:{dist[k]}" for k in ("A", "B", "C", "D", "E", "FX", "F") if dist[k]),
            })
        return rows

    def sort_rows(self, rows):
        return sorted(rows, key=lambda r: (r["avg_score"] is None, -(r["avg_score"] or 0)))

    def summarize(self, rows, raw):
        scored = [r for r in rows if r["avg_score"] is not None]
        best = scored[0] if scored else None
        return {
            "Викладачів": len(rows),
            "Найвищий середній бал": f'{best["teacher"]} ({best["avg_score"]})' if best else "—",
            "Середній бал по всіх викладачах": _avg(r["avg_score"] for r in scored),
        }


class AcademicDebtReport(Report):
    code = "academic-debts"
    title = "Звіт про академічні заборгованості"
    columns = (
        ("student", "Студент"), ("record_book", "№ залікової"), ("group", "Група"),
        ("subject", "Дисципліна"), ("teacher", "Викладач"), ("semester", "Семестр"),
        ("opened_on", "Відкрито"), ("days_open", "Днів"), ("attempts", "Спроб використано"),
        ("status", "Стан"),
    )

    def collect(self, session: Session, params: Params) -> Any:
        stmt = select(AcademicDebt).join(Student)
        status = params.get("status", "open")
        if status != "all":
            stmt = stmt.where(AcademicDebt.status == DebtStatus(status))
        if params.get("group_id"):
            stmt = stmt.where(Student.group_id == int(params["group_id"]))
        return list(session.scalars(stmt)), SettingsService(session).get_int("max_attempts")

    def build_rows(self, raw: Any, params: Params) -> List[Dict[str, Any]]:
        debts, max_attempts = raw
        today = date.today()
        rows = []
        for d in debts:
            used = sum(1 for g in d.student.grades if g.assignment_id == d.assignment_id)
            end = d.closed_on or today
            rows.append({
                "student": d.student.full_name,
                "record_book": d.student.record_book,
                "group": d.student.group.name,
                "subject": d.assignment.subject.name,
                "teacher": d.assignment.teacher.full_name,
                "semester": d.assignment.semester,
                "opened_on": d.opened_on.isoformat(),
                "days_open": (end - d.opened_on).days,
                "attempts": f"{used} з {max_attempts}",
                "status": "відкрита" if d.status == DebtStatus.OPEN else "закрита",
            })
        return rows

    def sort_rows(self, rows):
        return sorted(rows, key=lambda r: (r["group"], r["student"], r["subject"]))

    def summarize(self, rows, raw):
        debts, max_attempts = raw
        by_subject: Dict[str, int] = defaultdict(int)
        for r in rows:
            by_subject[r["subject"]] += 1
        worst = max(by_subject.items(), key=lambda kv: kv[1]) if by_subject else None
        return {
            "Заборгованостей": len(rows),
            "Студентів із заборгованостями": len({r["record_book"] for r in rows}),
            "Останній шанс (вичерпано всі спроби, крім однієї)": sum(
                1 for r in rows if r["status"] == "відкрита" and int(r["attempts"].split()[0]) >= max_attempts - 1),
            "Найпроблемніша дисципліна": f"{worst[0]} ({worst[1]})" if worst else "—",
        }
