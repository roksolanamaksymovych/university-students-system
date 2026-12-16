"""DTO (Pydantic-схеми) для REST API."""
from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models import AssessmentType, DebtStatus, Role, StudentStatus, WeekType


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(ORM):
    id: int
    username: str
    role: Role
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None
    display_name: str = ""


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- структура ----------
class FacultyIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=1, max_length=20)


class FacultyOut(ORM, FacultyIn):
    id: int


class SpecialtyIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=2, max_length=200)
    faculty_id: int


class SpecialtyOut(ORM, SpecialtyIn):
    id: int
    faculty_name: str = ""


class GroupIn(BaseModel):
    name: str = Field(min_length=2, max_length=30)
    course: int = Field(ge=1, le=6)
    specialty_id: int


class GroupOut(ORM, GroupIn):
    id: int
    specialty_name: str = ""
    faculty_name: str = ""
    students_count: int = 0


# ---------- люди ----------
class StudentIn(BaseModel):
    last_name: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: Optional[str] = None
    record_book: str = Field(min_length=1, max_length=20)
    email: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = None
    group_id: int


class StudentOut(ORM):
    id: int
    last_name: str
    first_name: str
    middle_name: Optional[str] = None
    full_name: str
    record_book: str
    email: Optional[str] = None
    phone: Optional[str] = None
    group_id: int
    group_name: str = ""
    course: int = 0
    specialty_name: str = ""
    faculty_name: str = ""
    status: StudentStatus
    status_title: str = ""
    gpa: Optional[float] = None
    open_debts: int = 0
    username: Optional[str] = None


class TeacherIn(BaseModel):
    last_name: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: Optional[str] = None
    position: str = Field(min_length=2, max_length=100)
    department: str = Field(min_length=2, max_length=200)
    email: Optional[str] = Field(default=None, max_length=120)


class TeacherOut(ORM, TeacherIn):
    id: int
    full_name: str
    email: Optional[str] = None
    username: Optional[str] = None


class SubjectIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    credits: float = Field(gt=0, le=30)
    hours: int = Field(gt=0, le=1000)
    assessment_type: AssessmentType


class SubjectOut(ORM, SubjectIn):
    id: int


class AssignmentIn(BaseModel):
    subject_id: int
    teacher_id: int
    group_id: int
    semester: int = Field(ge=1, le=12)
    pairs_per_week: int = Field(default=2, ge=1, le=6)


class AssignmentOut(ORM, AssignmentIn):
    id: int
    subject_name: str = ""
    assessment_type: AssessmentType
    credits: float = 0
    teacher_name: str = ""
    group_name: str = ""


# ---------- оцінки ----------
class GradeIn(BaseModel):
    student_id: int
    assignment_id: int
    score: int
    graded_on: Optional[date] = None


class GradeOut(ORM):
    id: int
    student_id: int
    student_name: str = ""
    assignment_id: int
    subject_name: str = ""
    teacher_name: str = ""
    semester: int = 0
    credits: float = 0
    assessment_type: AssessmentType
    score: int
    ects: str
    national: str
    passed: bool
    attempt: int
    graded_on: date


class DebtOut(ORM):
    id: int
    student_id: int
    student_name: str = ""
    group_name: str = ""
    assignment_id: int
    subject_name: str = ""
    teacher_name: str = ""
    semester: int = 0
    status: DebtStatus
    opened_on: date
    closed_on: Optional[date] = None
    attempts_used: int = 0


class JournalRow(BaseModel):
    student_id: int
    student_name: str
    record_book: str
    status: StudentStatus
    attempts: List[GradeOut]
    final_score: Optional[int] = None
    passed: bool = False
    can_grade: bool = True


class JournalOut(BaseModel):
    assignment: AssignmentOut
    max_attempts: int
    pass_threshold: int
    rows: List[JournalRow]


class TranscriptOut(BaseModel):
    student: StudentOut
    grades: List[GradeOut]
    debts: List[DebtOut]
    gpa: Optional[float]
    gpa_method: str
    earned_credits: float


# ---------- розклад ----------
class ScheduleEntryIn(BaseModel):
    assignment_id: int
    day_of_week: int = Field(ge=1, le=5)
    pair_number: int = Field(ge=1, le=6)
    week_type: WeekType = WeekType.ALL
    room: str = Field(min_length=1, max_length=20)
    lesson_type: str = Field(default="лекція", max_length=20)


class ScheduleEntryOut(ORM, ScheduleEntryIn):
    id: int
    subject_name: str = ""
    teacher_name: str = ""
    group_name: str = ""


class AutoScheduleIn(BaseModel):
    group_id: int
    semester: int = Field(ge=1, le=12)
    replace_existing: bool = True


# ---------- інше ----------
class NotificationOut(ORM):
    id: int
    message: str
    created_at: datetime
    is_read: bool


class StatusChangeIn(BaseModel):
    action: str = Field(pattern="^(expel|reinstate)$")


class SettingsOut(BaseModel):
    values: Dict[str, str]
    gpa_strategies: Dict[str, str]


class SettingsIn(BaseModel):
    values: Dict[str, str]


class PasswordIn(BaseModel):
    password: str = Field(min_length=4, max_length=100)


class ReportOut(BaseModel):
    code: str
    title: str
    generated_at: datetime
    params: Dict[str, Optional[str]] = {}
    columns: List[Dict[str, str]]
    rows: List[Dict]
    summary: Dict[str, object] = {}
