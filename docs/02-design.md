# 2. Проєктування системи

## 2.1. Архітектура

Застосунок побудовано за **багатошаровою (layered) архітектурою** з клієнт-серверною взаємодією через **REST API**.

![Архітектура](images/architecture.png)

| Шар | Пакет | Відповідальність |
|-----|-------|------------------|
| Представлення | `frontend/` | SPA на HTML/CSS/JS: кабінети студента й викладача, адмін-панель, звіти |
| Контролери | `app/api/` | REST-ендпоінти, перевірка ролей, перетворення DTO (GRASP **Controller**) |
| Сервіси | `app/services/` | Сценарії використання, транзакційна логіка, **Facade** |
| Домен | `app/domain/` | Бізнес-правила: оцінювання, середній бал, статус студента, валідація |
| Події | `app/events/` | Шина доменних подій та підписники (**Observer**) |
| Розклад / звіти | `app/schedule/`, `app/reports/` | Побудова розкладу, формування й експорт звітів |
| Доступ до даних | `app/repositories/` | Репозиторії над SQLAlchemy (GRASP **Pure Fabrication**) |
| Модель даних | `app/models/` | ORM-сутності, відображені в таблиці SQLite |

Залежності спрямовані лише «вниз»: контролери не працюють з БД напряму, доменні класи не знають про HTTP.

## 2.2. Модель даних

![ER-діаграма](images/er.png)

* `faculties → specialties → groups → students` — навчальна структура; курс студента визначається групою.
* `teaching_assignments` — навчальне доручення (предмет + викладач + група + семестр). Саме до нього прив'язуються оцінки, заборгованості та пари розкладу.
* `grades` зберігає **кожну спробу** складання (`attempt`), що дає повну історію перескладань.
* `academic_debts` — заборгованість з датами відкриття та закриття.
* `users` — облікові записи з роллю; запис студента чи викладача пов'язаний з відповідною сутністю.
* `system_settings` — налаштування, які адміністратор змінює без перезапуску (метод розрахунку середнього балу, прохідний бал, ліміт спроб).

## 2.3. Діаграма класів

![Діаграма класів](images/class-diagram.png)

Кольором позначено класи, що беруть участь у GoF-патернах (легенда — у верхньому лівому куті діаграми). Джерело: [`diagrams/class-diagram.puml`](diagrams/class-diagram.puml).

**Логіка функціонування.** Центральний сценарій системи — виставлення оцінки:

![Діаграма послідовності](images/sequence-grade.png)

1. Контролер `POST /api/grades` передає запит у `AcademicFacade.record_grade()`.
2. Фасад завантажує попередні спроби та налаштування і пропускає запит через **ланцюжок валідаторів**.
3. **Фабричний метод** створює об'єкт форми контролю (іспит / залік), який переводить бал у шкалу ECTS та національну шкалу.
4. Оцінка зберігається, і на **шину подій** публікується `GradeRecorded`.
5. Підписники незалежно один від одного: відкривають/закривають заборгованість і змінюють **стан** студента; перераховують середній бал обраною **стратегією**; створюють сповіщення; скидають **кеш звітів**.

## 2.4. Застосовані GoF-патерни

| Патерн | Тип | Класи | Навіщо в цій системі |
|--------|-----|-------|----------------------|
| **Singleton** | породжувальний | `SingletonMeta`, `AppConfig`, `Database`, `EventBus`, `ReportCache` | Один пул з'єднань з БД, одна конфігурація, одна шина подій і один кеш на процес. Потокобезпечний метаклас з подвійною перевіркою; `RLock`, бо `Database` створює `AppConfig` всередині конструктора |
| **Factory Method** | породжувальний | `AssessmentCreator` → `ExamAssessmentCreator`, `CreditAssessmentCreator`; продукти `ExamAssessment`, `CreditAssessment` | Іспит і залік однаково переводять бал у ECTS, але по-різному формують національну оцінку. Сервіс працює з абстрактним творцем, а новий тип контролю (напр. диф. залік) додається без змін у сервісі |
| **Builder** (+ Director) | породжувальний | `ScheduleBuilder`, `ScheduleDirector` | Пара розкладу має багато параметрів і перевіряється на конфлікти (група, викладач, аудиторія, тип тижня). Builder накопичує пари текучим інтерфейсом і атомарно зберігає їх у `build()`; Director містить «рецепт» автогенерації розкладу групи на семестр |
| **Facade** | структурний | `AcademicFacade` | Приховує від контролерів взаємодію репозиторіїв, валідаторів, фабрики, шини подій і сервісу середнього балу. Контролер викликає один метод `record_grade()` |
| **Decorator** | структурний | `ReportDecorator` → `CachedReport`, `TimedReport` | Додає звітам кешування та вимірювання часу формування, не змінюючи класів звітів. Декоратори комбінуються: `TimedReport(CachedReport(report))` |
| **Adapter** | структурний | `ReportExporter` → `CsvExportAdapter`, `JsonExportAdapter` | Адаптує несумісні інтерфейси `csv.writer` і `json` до єдиного `export(report) → ExportedFile`, з яким працює контролер експорту |
| **Strategy** | поведінковий | `GpaCalculator`, `GpaStrategy` → `ArithmeticMeanStrategy`, `CreditWeightedStrategy` | Метод розрахунку середнього балу обирає адміністратор у налаштуваннях; після зміни бал перераховується всім студентам |
| **State** | поведінковий | `StudentContext`, `StudentState` → `ActiveState`, `DebtorState`, `ExpelledState` | Поведінка студента залежить від статусу: відрахованому не можна виставити оцінку, боржник автоматично стає «активним» після закриття всіх боргів, поновлення можливе лише з `Expelled`. Замість розгалужень `if status == …` кожен стан сам визначає допустимі переходи |
| **Chain of Responsibility** | поведінковий | `GradeValidator` → `ScoreRangeValidator`, `StudentStatusValidator`, `GroupMembershipValidator`, `AlreadyPassedValidator`, `AttemptLimitValidator` | Кожне бізнес-правило оцінювання — окремий обробник. Порядок і склад перевірок змінюються в одному місці (`build_grade_validation_chain`) |
| **Observer** | поведінковий | `EventBus`, `EventListener` → `DebtTracker`, `GpaRecalculator`, `StudentNotifier`, `ReportCacheInvalidator` | Сервіс оцінок лише публікує подію й не знає, хто на неї реагує. Нову реакцію (напр. email-розсилку) можна додати без змін у сервісі |
| **Template Method** | поведінковий | `Report.generate()` → `GroupPerformanceReport`, `CoursePerformanceReport`, `TeacherStatisticsReport`, `AcademicDebtReport` | Алгоритм звіту незмінний (зібрати → згрупувати → відсортувати → підсумувати); підкласи перевизначають лише свої кроки |

### Як патерни працюють разом

* **Facade → Chain → Factory Method → Observer → State + Strategy.** Один виклик фасаду послідовно задіює п'ять патернів, і кожен з них відповідає за свою частину сценарію.
* **Observer + Decorator + Singleton.** `CachedReport` зберігає результати в `ReportCache` (Singleton), а `ReportCacheInvalidator` (Observer) очищає кеш при кожній зміні даних, тож звіти завжди актуальні.
* **Template Method + Decorator + Adapter.** `ReportFactory` створює конкретний звіт (Template Method) і обгортає його декораторами; результат експортується через адаптер.
* **Builder + Repository.** Builder перевіряє конфлікти як з уже збереженими парами (через `ScheduleRepository`), так і з ще не збереженими, накопиченими в ньому самому.

## 2.5. Принципи SOLID та GRASP

| Принцип | Де проявляється |
|---------|-----------------|
| **S**ingle Responsibility | Кожен валідатор перевіряє одне правило; кожен підписник виконує одну реакцію; репозиторії лише читають і записують дані |
| **O**pen/Closed | Нові стратегії, типи контролю, звіти, формати експорту, валідатори й підписники додаються новими класами та реєстрацією, без зміни наявного коду |
| **L**iskov Substitution | Будь-який `ReportDecorator` підставляється замість `Report`; будь-яка `GpaStrategy` — замість іншої |
| **I**nterface Segregation | Вузькі інтерфейси: `EventListener.handle`, `ReportExporter.export`, `GpaStrategy.calculate` |
| **D**ependency Inversion | Сервіси залежать від абстракцій (`Repository`, `GpaStrategy`, `AssessmentCreator`), а не від SQLAlchemy-запитів |
| GRASP **Controller** | REST-контролери в `app/api` лише приймають запит і делегують його сервісу |
| GRASP **Information Expert** | `Student.full_name`, мапери DTO, `ScheduleBuilder.find_conflict` знаходяться там, де є потрібні дані |
| GRASP **Creator** | `AssessmentCreator` створює `Assessment`; `ScheduleBuilder` створює `ScheduleEntry` |
| GRASP **Low Coupling / Indirection** | Шина подій відокремлює сервіс оцінок від обліку боргів, сповіщень і кешу |
| GRASP **Pure Fabrication** | Репозиторії, `EventBus`, `ReportCache` — штучні класи, яких немає в предметній області |
| GRASP **Polymorphism** | Стратегії, стани, валідатори, звіти замість умовних операторів |
| GRASP **High Cohesion** | Пакети згруповані за відповідальністю (`domain`, `events`, `reports`, `schedule`) |

## 2.6. REST API

Повна інтерактивна документація (Swagger UI) доступна після запуску за адресою `http://127.0.0.1:8000/docs`.

| Метод | Шлях | Роль | Опис |
|-------|------|------|------|
| POST | `/api/auth/login` | усі | Вхід, повертає Bearer-токен |
| GET | `/api/auth/me` | усі | Поточний користувач |
| GET/POST/PUT/DELETE | `/api/faculties`, `/api/specialties`, `/api/groups`, `/api/subjects` | читання — усі; зміни — адмін | Довідники |
| GET/POST/PUT/DELETE | `/api/students` | адмін (читання — також викладач) | Студенти з фільтрами `faculty_id, specialty_id, group_id, course, status, q` |
| POST | `/api/students/{id}/status` | адмін | Відрахувати / поновити (State) |
| GET | `/api/students/{id}/transcript` | адмін, викладач, сам студент | Залікова книжка |
| GET/POST/PUT/DELETE | `/api/teachers`, `/api/teachers/with-account` | адмін | Викладачі |
| GET/POST/PUT/DELETE | `/api/assignments` | адмін; викладач — лише свої | Навчальні доручення |
| GET | `/api/assignments/{id}/journal` | викладач (своє), адмін | Журнал оцінювання |
| POST | `/api/grades` | викладач (своє), адмін | Виставити оцінку (Facade) |
| DELETE | `/api/grades/{id}` | адмін | Видалити помилкову оцінку |
| GET | `/api/debts` | адмін, викладач | Заборгованості |
| GET/POST/DELETE | `/api/schedule` | читання — усі; зміни — адмін | Розклад групи / викладача |
| POST | `/api/schedule/generate` | адмін | Автогенерація розкладу (Builder) |
| GET | `/api/reports`, `/api/reports/{code}` | адмін, викладач | Звіти (Template Method + Decorator) |
| GET | `/api/reports/{code}/export?format=csv\|json` | адмін, викладач | Експорт (Adapter) |
| GET/PUT | `/api/admin/settings` | адмін | Налаштування (Strategy) |
| GET | `/api/admin/dashboard` | адмін | Показники для панелі деканату |
| GET | `/api/me/transcript`, `/api/me/schedule`, `/api/me/notifications` | студент | Кабінет студента |
| GET | `/api/me/assignments`, `/api/me/teacher` | викладач | Кабінет викладача |
