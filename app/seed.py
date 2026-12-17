"""Заповнення БД демонстраційними даними.

Запуск:  python -m app.seed

Оцінки виставляються через ``AcademicFacade`` — тобто проходять той самий
ланцюжок валідації та генерують ті самі події (борги, статуси, середній бал,
сповіщення), що й під час реальної роботи системи.
"""
import random
from datetime import date, timedelta

import app.models as m
from app import schemas
from app.core.database import Database
from app.core.security import hash_password
from app.events.bus import EventBus
from app.events.listeners import register_listeners
from app.schedule.builder import ScheduleBuilder, ScheduleDirector
from app.services.academic_facade import AcademicFacade
from app.services.catalog_service import StudentService

RNG = random.Random(2026)

FACULTIES = [
    ("Інститут комп'ютерних наук та інформаційних технологій", "ІКНІ", [
        ("121", "Інженерія програмного забезпечення", [("ПЗ-11", 1), ("ПЗ-21", 2), ("ПЗ-31", 3), ("ПЗ-41", 4)]),
        ("122", "Комп'ютерні науки", [("КН-21", 2), ("КН-32", 3)]),
    ]),
    ("Інститут економіки і менеджменту", "ІНЕМ", [
        ("051", "Економіка", [("ЕК-11", 1), ("ЕК-31", 3)]),
    ]),
]

TEACHERS = [
    ("Петренко", "Олег", "Іванович", "доцент", "Кафедра програмного забезпечення", "petrenko"),
    ("Коваленко", "Наталія", "Петрівна", "професор", "Кафедра програмного забезпечення", "kovalenko"),
    ("Шевчук", "Андрій", "Миколайович", "старший викладач", "Кафедра інформаційних систем", "shevchuk"),
    ("Бондаренко", "Ірина", "Василівна", "доцент", "Кафедра вищої математики", "bondarenko"),
    ("Мельник", "Тарас", "Олегович", "асистент", "Кафедра інформаційних систем", "melnyk"),
    ("Ткачук", "Оксана", "Романівна", "доцент", "Кафедра іноземних мов", "tkachuk"),
    ("Савчук", "Віктор", "Степанович", "професор", "Кафедра економічної теорії", "savchuk"),
    ("Гнатюк", "Людмила", "Ярославівна", "доцент", "Кафедра фінансів", "hnatiuk"),
]

# (назва, кредити, тип контролю, індекс викладача, для економістів?)
SUBJECTS = [
    ("Вища математика", 6, "exam", 3, None),
    ("Дискретна математика", 5, "exam", 3, "it"),
    ("Основи програмування", 6, "exam", 0, "it"),
    ("Об'єктно-орієнтоване програмування", 5, "exam", 0, "it"),
    ("Алгоритми та структури даних", 5, "exam", 1, "it"),
    ("Бази даних", 5, "exam", 2, "it"),
    ("Комп'ютерні мережі", 4, "credit", 4, "it"),
    ("Веб-технології", 4, "credit", 4, "it"),
    ("Документування ПЗ та шаблони проектування", 5, "exam", 1, "it"),
    ("Архітектура програмного забезпечення", 4, "exam", 1, "it"),
    ("Операційні системи", 4, "credit", 2, "it"),
    ("Іноземна мова", 3, "credit", 5, None),
    ("Фізичне виховання", 2, "credit", 4, None),
    ("Мікроекономіка", 5, "exam", 6, "econ"),
    ("Фінанси", 5, "exam", 7, "econ"),
    ("Статистика", 4, "credit", 6, "econ"),
    ("Економіка підприємства", 4, "exam", 7, "econ"),
]

LAST_NAMES = ["Іваненко", "Ковальчук", "Бойко", "Кравченко", "Олійник", "Шевченко", "Лисенко", "Мороз",
              "Поліщук", "Романюк", "Кравець", "Захарченко", "Гуменюк", "Дмитрук", "Литвин", "Марченко",
              "Сидоренко", "Федорук", "Харченко", "Яковенко", "Остапчук", "Пилипенко", "Гордієнко", "Вовк"]
FIRST_NAMES_M = ["Андрій", "Богдан", "Дмитро", "Максим", "Назар", "Остап", "Тарас", "Юрій", "Олександр", "Роман"]
FIRST_NAMES_F = ["Анна", "Вікторія", "Дарина", "Олена", "Софія", "Христина", "Юлія", "Марія", "Ірина", "Соломія"]
MIDDLE_M = ["Андрійович", "Богданович", "Іванович", "Петрович", "Романович", "Степанович"]
MIDDLE_F = ["Андріївна", "Богданівна", "Іванівна", "Петрівна", "Романівна", "Степанівна"]
TRANSLIT = str.maketrans({"П": "p", "З": "z", "К": "k", "Н": "n", "Е": "e"})

CURRENT_DATE = date(2026, 12, 15)


def session_date(semester: int, course: int) -> date:
    """Дата сесії: непарний семестр — січень, парний — червень відповідного року навчання."""
    current_semester = course * 2 - 1
    if semester == current_semester:
        return CURRENT_DATE - timedelta(days=RNG.randint(1, 7))  # заліки поточного семестру
    return date(2026, 6, RNG.randint(5, 25))                     # минулий (весняний) семестр


def run() -> None:
    db = Database()
    db.drop_all()
    db.create_all()
    register_listeners(EventBus())
    s = db.session()

    admin = m.User(username="admin", password_hash=hash_password("admin123"), role=m.Role.ADMIN)
    s.add(admin)

    teachers = []
    for last, first, middle, pos, dep, login in TEACHERS:
        t = m.Teacher(last_name=last, first_name=first, middle_name=middle, position=pos, department=dep,
                      email=f"{login}@univ.edu.ua")
        s.add(t)
        s.flush()
        s.add(m.User(username=login, password_hash=hash_password("teacher123"), role=m.Role.TEACHER, teacher_id=t.id))
        teachers.append(t)

    subjects = []
    for name, credits, kind, t_idx, track in SUBJECTS:
        subj = m.Subject(name=name, credits=credits, hours=int(credits * 30), assessment_type=m.AssessmentType(kind))
        s.add(subj)
        subjects.append((subj, t_idx, track))
    s.flush()

    groups = []
    for f_name, f_code, specialties in FACULTIES:
        fac = m.Faculty(name=f_name, code=f_code)
        s.add(fac)
        for sp_code, sp_name, group_list in specialties:
            sp = m.Specialty(code=sp_code, name=sp_name, faculty=fac)
            s.add(sp)
            for g_name, course in group_list:
                g = m.Group(name=g_name, course=course, specialty=sp)
                s.add(g)
                groups.append((g, "econ" if f_code == "ІНЕМ" else "it"))
    s.flush()

    # ----- студенти -----
    students_by_group = {}
    used_names = set()
    for g, _track in groups:
        members = []
        for i in range(RNG.randint(7, 9)):
            female = RNG.random() < 0.5
            while True:
                last = RNG.choice(LAST_NAMES)
                first = RNG.choice(FIRST_NAMES_F if female else FIRST_NAMES_M)
                if (last, first) not in used_names:
                    used_names.add((last, first))
                    break
            middle = RNG.choice(MIDDLE_F if female else MIDDLE_M)
            record = f"{g.name.split('-')[0]}{26 - g.course}{g.id:02d}{i + 1:02d}"
            login = record.translate(TRANSLIT).lower()
            st = m.Student(last_name=last, first_name=first, middle_name=middle, record_book=record,
                           email=f"{login}@student.univ.edu.ua", phone=f"+38067{RNG.randint(1000000, 9999999)}",
                           group=g, status=m.StudentStatus.ACTIVE)
            s.add(st)
            s.flush()
            s.add(m.User(username=login, password_hash=hash_password("student123"), role=m.Role.STUDENT,
                         student_id=st.id))
            members.append((st, RNG.gauss(77, 11)))  # «здібності» студента
        students_by_group[g.id] = members
    s.flush()

    # ----- навчальні доручення: минулий та поточний семестри -----
    assignments = []
    for g, track in groups:
        current = g.course * 2 - 1
        semesters = [current] if g.course == 1 else [current - 1, current]
        pool = [x for x in subjects if x[2] in (None, track)]
        RNG.shuffle(pool)
        for idx, sem in enumerate(semesters):
            chunk = pool[idx * 4:(idx + 1) * 4] or pool[:4]
            for subj, t_idx, _ in chunk:
                a = m.TeachingAssignment(subject=subj, teacher=teachers[t_idx], group=g, semester=sem,
                                         pairs_per_week=2 if subj.credits >= 5 else 1)
                s.add(a)
                assignments.append(a)
    s.flush()

    # ----- розклад поточного семестру (Builder/Director) -----
    for g, _ in groups:
        ScheduleDirector(ScheduleBuilder(s)).generate_for_group(g.id, g.course * 2 - 1)

    # ----- оцінки через фасад -----
    facade = AcademicFacade(s)
    for a in assignments:
        current = a.group.course * 2 - 1
        is_current = a.semester == current
        if is_current and a.subject.assessment_type == m.AssessmentType.EXAM:
            continue  # іспити поточного семестру ще попереду (зимова сесія)
        when = session_date(a.semester, a.group.course)
        for st, ability in students_by_group[a.group_id]:
            score = int(max(25, min(100, RNG.gauss(ability, 9))))
            facade.record_grade(schemas.GradeIn(student_id=st.id, assignment_id=a.id, score=score,
                                                graded_on=when), admin)
            if score < 60 and not is_current and RNG.random() < 0.6:
                retake = int(max(45, min(85, RNG.gauss(ability + 4, 8))))
                facade.record_grade(schemas.GradeIn(student_id=st.id, assignment_id=a.id, score=retake,
                                                    graded_on=date(2026, 9, RNG.randint(10, 25))), admin)
    s.flush()

    # ----- одного з боржників відраховуємо (демонстрація State) -----
    debtors = s.query(m.Student).filter(m.Student.status == m.StudentStatus.DEBTOR).all()
    if debtors:
        worst = max(debtors, key=lambda x: len([d for d in x.debts if d.status == m.DebtStatus.OPEN]))
        StudentService(s).change_status(worst.id, "expel")

    s.commit()
    print(f"Створено: груп {len(groups)}, студентів {s.query(m.Student).count()}, "
          f"викладачів {len(teachers)}, предметів {len(subjects)}, доручень {len(assignments)}, "
          f"оцінок {s.query(m.Grade).count()}, заборгованостей {s.query(m.AcademicDebt).count()}, "
          f"пар у розкладі {s.query(m.ScheduleEntry).count()}")
    print("Логіни: admin/admin123, petrenko/teacher123, студенти — номер залікової латиницею / student123")
    s.close()


if __name__ == "__main__":
    run()
