"""ORM-моделі предметної області."""
from app.models.entities import (
    AcademicDebt,
    AssessmentType,
    DebtStatus,
    Faculty,
    Grade,
    Group,
    Notification,
    Role,
    ScheduleEntry,
    Specialty,
    Student,
    StudentStatus,
    Subject,
    SystemSetting,
    Teacher,
    TeachingAssignment,
    User,
    WeekType,
)

__all__ = [
    "AcademicDebt", "AssessmentType", "DebtStatus", "Faculty", "Grade", "Group",
    "Notification", "Role", "ScheduleEntry", "Specialty", "Student", "StudentStatus",
    "Subject", "SystemSetting", "Teacher", "TeachingAssignment", "User", "WeekType",
]
