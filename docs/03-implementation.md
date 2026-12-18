# 3. Реалізація

## 3.1. Технологічний стек

| Частина | Технологія | Чому обрано |
|---------|------------|-------------|
| Мова бекенду | **Python 3.9+** | Лаконічний синтаксис для ООП і патернів, абстрактні класи (`abc`), dataclasses |
| Веб-фреймворк | **FastAPI** | REST API з автоматичною валідацією запитів та генерацією документації OpenAPI/Swagger; механізм залежностей (`Depends`) для сесій БД і перевірки ролей |
| ORM | **SQLAlchemy 2.0** | Типізоване відображення класів у таблиці (`Mapped[...]`), зв'язки, транзакції |
| Валідація / DTO | **Pydantic 2** | Схеми запитів і відповідей, перевірка діапазонів (курс 1–6, семестр 1–12 тощо) |
| БД | **SQLite** | Не потребує встановлення сервера; увімкнено зовнішні ключі (`PRAGMA foreign_keys=ON`). Перехід на PostgreSQL — зміною `DATABASE_URL` |
| Сервер | **Uvicorn** | ASGI-сервер для FastAPI |
| Фронтенд | **HTML + CSS + JavaScript (ES2020)** | SPA без фреймворків і збирання: hash-маршрутизація, `fetch` до REST API |
| Безпека | `hashlib.pbkdf2_hmac`, `hmac` | Хешування паролів із сіллю; підписані токени з терміном дії (спрощений аналог JWT) |
| Тестування | **pytest**, FastAPI TestClient | 30 тестів: модульні тести патернів та інтеграційні тести API |
| Діаграми | **PlantUML** | Діаграми як код, зберігаються в репозиторії (`docs/diagrams/*.puml`) |

## 3.2. Основні модулі

### `app/core` — інфраструктура
* `singleton.py` — потокобезпечний метаклас **Singleton**.
* `config.py` — `AppConfig`: налаштування зі змінних середовища.
* `database.py` — `Database`: engine та фабрика сесій; `get_session()` — залежність FastAPI, що відкриває одну транзакцію на HTTP-запит (Unit of Work) і робить `commit` або `rollback`.
* `security.py` — хешування паролів, створення й перевірка токенів.

### `app/models` — сутності
`Faculty`, `Specialty`, `Group`, `Student`, `Teacher`, `Subject`, `TeachingAssignment`, `Grade`, `AcademicDebt`, `ScheduleEntry`, `User`, `Notification`, `SystemSetting`. Переліки: `Role`, `AssessmentType`, `StudentStatus`, `DebtStatus`, `WeekType`.

### `app/domain` — бізнес-правила (без залежності від HTTP)
* `assessment.py` — **Factory Method**: переведення балу в ECTS і національну шкалу для іспиту та заліку.
* `gpa.py` — **Strategy**: середнє арифметичне або зважене на кредити.
* `student_state.py` — **State**: статуси «навчається / має борги / відрахований» і переходи між ними.
* `grade_validation.py` — **Chain of Responsibility**: п'ять перевірок перед збереженням оцінки.
* `errors.py` — доменні винятки, які обробник у `main.py` перетворює на HTTP-коди 400/401/403/404/409/422.

### `app/events` — події (**Observer**)
`EventBus` (Singleton) і події `GradeRecorded`, `DebtOpened`, `DebtClosed`, `StudentStatusChanged`, `DataChanged`. Підписники: `DebtTracker`, `GpaRecalculator`, `StudentNotifier`, `ReportCacheInvalidator`.

### `app/repositories` — доступ до даних
Узагальнений `Repository[T]` і 13 конкретних репозиторіїв із пошуком і фільтрами, наприклад `StudentRepository.search(faculty_id, specialty_id, group_id, course, status, q)` або `ScheduleRepository.in_slot(day, pair, week)`.

### `app/services` — сценарії використання
* `academic_facade.py` — **Facade**: `record_grade`, `delete_grade`, `transcript`, `journal`, `dashboard`.
* `catalog_service.py` — CRUD довідників, облікові записи, зміна статусу студента.
* `gpa_service.py`, `settings_service.py`, `schedule_service.py`, `mappers.py`.

### `app/schedule` — **Builder**
`ScheduleBuilder` з текучим інтерфейсом і перевіркою конфліктів; `ScheduleDirector` автоматично генерує розклад групи на семестр.

### `app/reports` — звіти
* `base.py` — **Template Method** (`Report.generate`).
* `reports.py` — 4 звіти.
* `decorators.py` — **Decorator** (`CachedReport`, `TimedReport`), кеш (Singleton) і підписник для його скидання.
* `factory.py` — фабрика звітів.
* `exporters.py` — **Adapter** для CSV/JSON.

### `app/api` — REST-контролери
`auth`, `catalog` (генератор CRUD-маршрутів `crud_router`), `academic`, `schedule`, `reports`, `me` (кабінети), `admin`. Права перевіряються залежностями `admin_only`, `staff_only`, `require(Role...)`.

### `frontend` — клієнт
* `api.js` — REST-клієнт.
* `ui.js` — таблиці, плитки, бейджі статусів, модальні форми, сітка розкладу.
* `student.js`, `teacher.js`, `admin.js`, `reports.js` — сторінки за ролями.
* `app.js` — маршрутизатор і меню.

### Ключовий фрагмент: виставлення оцінки

```python
def record_grade(self, data: schemas.GradeIn, actor: User) -> Grade:
    student = self.students.get_or_404(data.student_id)
    assignment = self.assignments.get_or_404(data.assignment_id)
    self._ensure_can_grade(actor, assignment.teacher_id)

    previous = self.grades.attempts(student.id, assignment.id)
    self._validator.handle(GradeRequest(...))                     # Chain of Responsibility

    result = creator_for(assignment.subject.assessment_type,       # Factory Method
                         self.settings.get_int("pass_threshold")).evaluate(data.score)
    grade = self.grades.add(Grade(..., attempt=len(previous) + 1))
    self.bus.publish(GradeRecorded(self.session, grade))          # Observer → State, Strategy
    return grade
```

## 3.3. Результати

### Вхід до системи
![Вхід](images/login.png)

### Адмін-панель
| | |
|---|---|
| ![Панель деканату](images/admin-dashboard.png) Панель деканату | ![Студенти](images/admin-students.png) Студенти з фільтрами |
| ![Картка студента](images/admin-student-card.png) Картка студента: оцінки, борги, відрахування | ![Структура](images/admin-structure.png) Факультети, спеціальності, групи |
| ![Викладачі](images/admin-teachers.png) Викладачі | ![Предмети](images/admin-subjects.png) Предмети |
| ![Доручення](images/admin-assignments.png) Навчальні доручення | ![Оцінки](images/admin-grades.png) Оцінки |
| ![Заборгованості](images/admin-debts.png) Заборгованості | ![Розклад](images/admin-schedule.png) Розклад з автогенерацією |
| ![Налаштування](images/admin-settings.png) Налаштування | |

### Звіти
| | |
|---|---|
| ![Успішність за групами](images/report-groups.png) | ![Успішність за курсами](images/report-courses.png) |
| ![Статистика викладачів](images/report-teachers.png) | ![Академічні борги](images/report-debts.png) |

### Кабінет викладача
| | |
|---|---|
| ![Дисципліни](images/teacher-assignments.png) Мої дисципліни | ![Журнал](images/teacher-journal.png) Журнал оцінювання |
| ![Розклад](images/teacher-schedule.png) Розклад | ![Статистика](images/teacher-stats.png) Статистика груп |

### Кабінет студента
| | |
|---|---|
| ![Головна](images/student-dashboard.png) Головна | ![Залікова](images/student-grades.png) Залікова книжка |
| ![Розклад](images/student-schedule.png) Розклад | ![Сповіщення](images/student-notifications.png) Сповіщення |

### База даних
![Структура БД](images/db-schema.png)
![Приклади даних](images/db-data.png)

### Тести

```
$ python -m pytest -q
..............................                                           [100%]
30 passed
```
