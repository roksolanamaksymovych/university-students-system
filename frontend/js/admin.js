// Адмін-панель (деканат): довідники, студенти, доручення, оцінки, борги, розклад, налаштування.
const Ref = {
  // кеш довідників для випадаючих списків
  async load() {
    const [faculties, specialties, groups, teachers, subjects] = await Promise.all([
      Api.get("/api/faculties"), Api.get("/api/specialties"), Api.get("/api/groups"),
      Api.get("/api/teachers"), Api.get("/api/subjects"),
    ]);
    Object.assign(this, { faculties, specialties, groups, teachers, subjects });
    return this;
  },
  groupOpts(empty) { return options(this.groups, "id", (g) => `${g.name} (${g.course} курс)`, empty); },
  facultyOpts(empty) { return options(this.faculties, "id", (f) => f.name, empty); },
  specialtyOpts(empty) { return options(this.specialties, "id", (s) => `${s.code} ${s.name}`, empty); },
  teacherOpts(empty) { return options(this.teachers, "id", (t) => t.full_name, empty); },
  subjectOpts(empty) { return options(this.subjects, "id", (s) => `${s.name} (${ASSESS[s.assessment_type]})`, empty); },
};

const query = (obj) => new URLSearchParams(Object.entries(obj).filter(([, v]) => v !== "" && v !== null && v !== undefined)).toString();

const AdminViews = {
  async dashboard(el) {
    const [d, debts, groupsReport] = await Promise.all([
      Api.get("/api/admin/dashboard"), Api.get("/api/debts?status=open"), Api.get("/api/reports/group-performance"),
    ]);
    el.innerHTML = `<div class="page-head"><div><h1>Панель деканату</h1><div class="muted">Загальний стан навчального процесу</div></div></div>
      ${tiles([
        { label: "Студентів", value: d.students, hint: `${d.active} навчаються` },
        { label: "Боржників", value: d.debtors, hint: `відраховано: ${d.expelled}` },
        { label: "Відкритих заборгованостей", value: d.open_debts },
        { label: "Виставлено оцінок", value: d.grades },
        { label: "Середній бал по ВНЗ", value: fmt(d.avg_gpa, 2) },
      ])}
      <div class="two-col">
        <div><h2>Середній бал за групами</h2>${table([
          { title: "Група", key: "name" }, { title: "Курс", key: "course", cls: "num" },
          { title: "Середній бал", render: (r) => scoreBar(r.avg_score) },
          { title: "Боржників", key: "debtors", cls: "num" },
        ], groupsReport.rows)}</div>
        <div><h2>Останні заборгованості</h2>${table([
          { title: "Студент", render: (x) => `${esc(x.student_name)}<div class="muted">${esc(x.group_name)}</div>` },
          { title: "Дисципліна", key: "subject_name" },
          { title: "Спроб", key: "attempts_used", cls: "num" },
        ], debts.slice(0, 8), "Заборгованостей немає")}</div>
      </div>`;
  },

  // ---------------- студенти ----------------
  async students(el) {
    await Ref.load();
    const f = { q: App.param("q") || "", faculty_id: App.param("faculty_id") || "", group_id: App.param("group_id") || "",
      course: App.param("course") || "", status: App.param("status") || "" };
    const list = await Api.get("/api/students?" + query(f));
    const sel = (name, opts) => `<select name="${name}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(f[name]) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
    el.innerHTML = `<div class="page-head"><div><h1>Студенти</h1><div class="muted">Знайдено: ${list.length}</div></div><button class="primary" id="add">+ Додати студента</button></div>
      <form class="filters" id="filters">
        <div class="field"><label>Пошук (ПІБ / № залікової)</label><input name="q" value="${esc(f.q)}"></div>
        <div class="field"><label>Факультет</label>${sel("faculty_id", Ref.facultyOpts("усі"))}</div>
        <div class="field"><label>Група</label>${sel("group_id", Ref.groupOpts("усі"))}</div>
        <div class="field"><label>Курс</label>${sel("course", [["", "усі"], ...[1, 2, 3, 4, 5, 6].map((c) => [c, c + " курс"])])}</div>
        <div class="field"><label>Статус</label>${sel("status", [["", "усі"], ["active", "навчається"], ["debtor", "має борги"], ["expelled", "відрахований"]])}</div>
        <button class="primary">Застосувати</button><a class="btn" href="#/students">Скинути</a>
      </form>
      ${table([
        { title: "ПІБ", render: (s) => `<a href="#/student?id=${s.id}">${esc(s.full_name)}</a>` },
        { title: "№ залікової", key: "record_book" },
        { title: "Група", key: "group_name" },
        { title: "Курс", key: "course", cls: "num" },
        { title: "Спеціальність", key: "specialty_name" },
        { title: "Середній бал", render: (s) => scoreBar(s.gpa) },
        { title: "Борги", key: "open_debts", cls: "num" },
        { title: "Статус", render: (s) => statusBadge(s.status) },
        { title: "", render: (s) => `<div class="actions"><button class="small" data-edit="${s.id}">Редагувати</button><button class="small danger" data-del="${s.id}">✕</button></div>` },
      ], list, "Студентів не знайдено")}`;

    el.querySelector("#filters").onsubmit = (e) => { e.preventDefault(); location.hash = "#/students?" + query(Object.fromEntries(new FormData(e.target))); };
    const fields = (withAccount) => [
      { name: "last_name", label: "Прізвище", required: true }, { name: "first_name", label: "Ім'я", required: true },
      { name: "middle_name", label: "По батькові" }, { name: "record_book", label: "№ залікової книжки", required: true },
      { name: "group_id", label: "Група", type: "select", options: Ref.groupOpts(), required: true },
      { name: "phone", label: "Телефон" }, { name: "email", label: "Email", type: "email", full: true },
      ...(withAccount ? [{ name: "username", label: "Логін (необов'язково)" }, { name: "password", label: "Пароль", type: "password" }] : []),
    ];
    el.querySelector("#add").onclick = () => openForm({ title: "Новий студент", fields: fields(true),
      onSubmit: async (data) => { await Api.post("/api/students", data); toast("Студента додано"); App.render(); } });
    el.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => {
      const s = list.find((x) => x.id === +b.dataset.edit);
      openForm({ title: "Редагування студента", fields: fields(false), values: s,
        onSubmit: async (data) => { await Api.put(`/api/students/${s.id}`, data); toast("Збережено"); App.render(); } });
    }));
    el.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => confirmAction("Видалити студента разом з оцінками?", async () => {
      await Api.del(`/api/students/${b.dataset.del}`); toast("Видалено"); App.render();
    })));
  },

  async student(el) {
    const id = App.param("id");
    const t = await Api.get(`/api/students/${id}/transcript`);
    const s = t.student;
    el.innerHTML = `<div class="page-head"><div><a href="#/students">← до списку</a><h1>${esc(s.full_name)}</h1>
        <div class="muted">${esc(s.record_book)} · ${esc(s.group_name)}, ${s.course} курс · ${esc(s.specialty_name)} · логін: ${esc(s.username || "—")}</div></div>
        <div class="actions">${statusBadge(s.status)}
          ${s.status === "expelled" ? '<button id="reinstate">Поновити</button>' : '<button class="danger" id="expel">Відрахувати</button>'}
          <button id="pwd">Змінити пароль</button></div></div>
      ${tiles([
        { label: "Середній бал", value: fmt(t.gpa, 2), hint: t.gpa_method },
        { label: "Кредитів ЄКТС", value: fmt(t.earned_credits) },
        { label: "Оцінок", value: t.grades.length },
        { label: "Відкриті борги", value: t.debts.filter((d) => d.status === "open").length },
      ])}
      <h2>Оцінки</h2>${table([
        { title: "Сем.", key: "semester", cls: "num" }, { title: "Дисципліна", key: "subject_name" },
        { title: "Контроль", render: (g) => ASSESS[g.assessment_type] }, { title: "Спроба", key: "attempt", cls: "num" },
        { title: "Бал", render: (g) => scoreBar(g.score) }, { title: "ECTS", key: "ects" },
        { title: "Оцінка", render: (g) => passBadge(g.passed, g.national) }, { title: "Дата", render: (g) => fmtDate(g.graded_on) },
      ], t.grades)}
      <h2>Заборгованості</h2>${table([
        { title: "Дисципліна", key: "subject_name" }, { title: "Викладач", key: "teacher_name" },
        { title: "Відкрито", render: (d) => fmtDate(d.opened_on) }, { title: "Закрито", render: (d) => fmtDate(d.closed_on) },
        { title: "Спроб", key: "attempts_used", cls: "num" }, { title: "Стан", render: (d) => debtBadge(d.status) },
      ], t.debts, "Заборгованостей не було")}`;
    const change = (action, msg) => confirmAction(msg, async () => {
      await Api.post(`/api/students/${id}/status`, { action }); toast("Статус змінено"); App.render();
    });
    el.querySelector("#expel")?.addEventListener("click", () => change("expel", "Відрахувати студента?"));
    el.querySelector("#reinstate")?.addEventListener("click", () => change("reinstate", "Поновити студента?"));
    el.querySelector("#pwd").onclick = () => openForm({ title: "Новий пароль", fields: [{ name: "password", label: "Пароль", type: "password", required: true, full: true }],
      onSubmit: async (data) => { await Api.post(`/api/students/${id}/password`, data); toast("Пароль змінено"); } });
  },

  // ---------------- викладачі ----------------
  async teachers(el) {
    const list = await Api.get("/api/teachers");
    const fields = (withAccount) => [
      { name: "last_name", label: "Прізвище", required: true }, { name: "first_name", label: "Ім'я", required: true },
      { name: "middle_name", label: "По батькові" }, { name: "position", label: "Посада", required: true },
      { name: "department", label: "Кафедра", required: true, full: true }, { name: "email", label: "Email", type: "email", full: true },
      ...(withAccount ? [{ name: "username", label: "Логін" }, { name: "password", label: "Пароль", type: "password" }] : []),
    ];
    el.innerHTML = `<div class="page-head"><h1>Викладачі</h1><button class="primary" id="add">+ Додати викладача</button></div>
      ${table([
        { title: "ПІБ", key: "full_name" }, { title: "Посада", key: "position" }, { title: "Кафедра", key: "department" },
        { title: "Email", key: "email" }, { title: "Логін", key: "username" },
        { title: "", render: (t) => `<div class="actions"><a class="btn small" href="#/schedule?teacher_id=${t.id}">Розклад</a><button class="small" data-edit="${t.id}">Редагувати</button><button class="small danger" data-del="${t.id}">✕</button></div>` },
      ], list)}`;
    el.querySelector("#add").onclick = () => openForm({ title: "Новий викладач", fields: fields(true),
      onSubmit: async (data) => { await Api.post("/api/teachers/with-account", data); toast("Викладача додано"); App.render(); } });
    el.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => {
      const t = list.find((x) => x.id === +b.dataset.edit);
      openForm({ title: "Редагування викладача", fields: fields(false), values: t,
        onSubmit: async (data) => { await Api.put(`/api/teachers/${t.id}`, data); toast("Збережено"); App.render(); } });
    }));
    el.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => confirmAction("Видалити викладача?", async () => {
      await Api.del(`/api/teachers/${b.dataset.del}`); App.render();
    })));
  },

  // ---------------- предмети ----------------
  async subjects(el) {
    const list = await Api.get("/api/subjects");
    const fields = [
      { name: "name", label: "Назва", required: true, full: true },
      { name: "credits", label: "Кредити ЄКТС", type: "number", step: "0.5", min: 0.5, required: true },
      { name: "hours", label: "Годин", type: "number", min: 1, required: true },
      { name: "assessment_type", label: "Форма контролю", type: "select", options: [["exam", "іспит"], ["credit", "залік"]], full: true },
    ];
    el.innerHTML = `<div class="page-head"><h1>Предмети</h1><button class="primary" id="add">+ Додати предмет</button></div>
      ${table([
        { title: "Назва", key: "name" }, { title: "Кредити", key: "credits", cls: "num" }, { title: "Годин", key: "hours", cls: "num" },
        { title: "Контроль", render: (s) => `<span class="badge neutral">${ASSESS[s.assessment_type]}</span>` },
        { title: "", render: (s) => `<div class="actions"><button class="small" data-edit="${s.id}">Редагувати</button><button class="small danger" data-del="${s.id}">✕</button></div>` },
      ], list)}`;
    crudButtons(el, list, "/api/subjects", fields, "предмет");
  },

  // ---------------- структура ----------------
  async structure(el) {
    await Ref.load();
    el.innerHTML = `<div class="page-head"><h1>Факультети, спеціальності, групи</h1></div>
      <div class="page-head"><h2 style="margin:0">Факультети</h2><button class="primary" id="add-f">+ Факультет</button></div><div id="f"></div>
      <div class="page-head"><h2 style="margin:0">Спеціальності</h2><button class="primary" id="add-s">+ Спеціальність</button></div><div id="s"></div>
      <div class="page-head"><h2 style="margin:0">Групи</h2><button class="primary" id="add-g">+ Група</button></div><div id="g"></div>`;
    const act = (prefix, x) => `<div class="actions"><button class="small" data-edit-${prefix}="${x.id}">Редагувати</button><button class="small danger" data-del-${prefix}="${x.id}">✕</button></div>`;
    el.querySelector("#f").innerHTML = table([{ title: "Код", key: "code" }, { title: "Назва", key: "name" }, { title: "", render: (x) => act("f", x) }], Ref.faculties);
    el.querySelector("#s").innerHTML = table([{ title: "Код", key: "code" }, { title: "Назва", key: "name" }, { title: "Факультет", key: "faculty_name" }, { title: "", render: (x) => act("s", x) }], Ref.specialties);
    el.querySelector("#g").innerHTML = table([{ title: "Група", key: "name" }, { title: "Курс", key: "course", cls: "num" }, { title: "Спеціальність", key: "specialty_name" },
      { title: "Факультет", key: "faculty_name" }, { title: "Студентів", key: "students_count", cls: "num" },
      { title: "", render: (x) => `<div class="actions"><a class="btn small" href="#/students?group_id=${x.id}">Студенти</a></div>${act("g", x)}` }], Ref.groups);

    const defs = {
      f: ["/api/faculties", Ref.faculties, [{ name: "name", label: "Назва", required: true, full: true }, { name: "code", label: "Код", required: true }], "факультет"],
      s: ["/api/specialties", Ref.specialties, [{ name: "code", label: "Код", required: true }, { name: "name", label: "Назва", required: true },
        { name: "faculty_id", label: "Факультет", type: "select", options: Ref.facultyOpts(), full: true }], "спеціальність"],
      g: ["/api/groups", Ref.groups, [{ name: "name", label: "Назва", required: true }, { name: "course", label: "Курс", type: "number", min: 1, max: 6, required: true },
        { name: "specialty_id", label: "Спеціальність", type: "select", options: Ref.specialtyOpts(), full: true }], "групу"],
    };
    Object.entries(defs).forEach(([p, [url, list, fields, title]]) => {
      el.querySelector(`#add-${p}`).onclick = () => openForm({ title: `Додати ${title}`, fields,
        onSubmit: async (d) => { await Api.post(url, d); toast("Додано"); App.render(); } });
      el.querySelectorAll(`[data-edit-${p}]`).forEach((b) => (b.onclick = () => {
        const x = list.find((i) => i.id === +b.getAttribute(`data-edit-${p}`));
        openForm({ title: `Редагувати ${title}`, fields, values: x, onSubmit: async (d) => { await Api.put(`${url}/${x.id}`, d); toast("Збережено"); App.render(); } });
      }));
      el.querySelectorAll(`[data-del-${p}]`).forEach((b) => (b.onclick = () => confirmAction(`Видалити ${title}?`, async () => {
        await Api.del(`${url}/${b.getAttribute(`data-del-${p}`)}`); App.render();
      })));
    });
  },

  // ---------------- навчальні доручення ----------------
  async assignments(el) {
    await Ref.load();
    const f = { group_id: App.param("group_id") || "", teacher_id: App.param("teacher_id") || "", semester: App.param("semester") || "" };
    const list = await Api.get("/api/assignments?" + query(f));
    const fields = [
      { name: "subject_id", label: "Предмет", type: "select", options: Ref.subjectOpts(), full: true },
      { name: "teacher_id", label: "Викладач", type: "select", options: Ref.teacherOpts(), full: true },
      { name: "group_id", label: "Група", type: "select", options: Ref.groupOpts() },
      { name: "semester", label: "Семестр", type: "number", min: 1, max: 12, required: true },
      { name: "pairs_per_week", label: "Пар на тиждень", type: "number", min: 1, max: 6, value: 2, required: true },
    ];
    const sel = (name, opts) => `<select name="${name}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(f[name]) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
    el.innerHTML = `<div class="page-head"><div><h1>Навчальні доручення</h1><div class="muted">Хто, що, якій групі та в якому семестрі викладає</div></div><button class="primary" id="add">+ Призначити</button></div>
      <form class="filters" id="filters">
        <div class="field"><label>Група</label>${sel("group_id", Ref.groupOpts("усі"))}</div>
        <div class="field"><label>Викладач</label>${sel("teacher_id", Ref.teacherOpts("усі"))}</div>
        <div class="field"><label>Семестр</label><input name="semester" type="number" min="1" max="12" value="${esc(f.semester)}" style="width:90px"></div>
        <button class="primary">Застосувати</button><a class="btn" href="#/assignments">Скинути</a>
      </form>
      ${table([
        { title: "Предмет", key: "subject_name" }, { title: "Контроль", render: (a) => ASSESS[a.assessment_type] },
        { title: "Викладач", key: "teacher_name" }, { title: "Група", key: "group_name" },
        { title: "Семестр", key: "semester", cls: "num" }, { title: "Пар/тижд.", key: "pairs_per_week", cls: "num" },
        { title: "", render: (a) => `<div class="actions"><a class="btn small" href="#/journal?id=${a.id}">Журнал</a><button class="small" data-edit="${a.id}">Редагувати</button><button class="small danger" data-del="${a.id}">✕</button></div>` },
      ], list)}`;
    el.querySelector("#filters").onsubmit = (e) => { e.preventDefault(); location.hash = "#/assignments?" + query(Object.fromEntries(new FormData(e.target))); };
    crudButtons(el, list, "/api/assignments", fields, "доручення");
  },

  // ---------------- журнал (адмін може виставляти оцінки будь-якої дисципліни) ----------------
  journal: (el) => TeacherViews.journal(el),

  // ---------------- оцінки ----------------
  async grades(el) {
    const list = await Api.get("/api/grades");
    el.innerHTML = `<div class="page-head"><div><h1>Оцінки</h1><div class="muted">Останні 300 записів. Виставлення оцінок — через журнал навчального доручення.</div></div><a class="btn primary" href="#/assignments">Відкрити журнали →</a></div>
      ${table([
        { title: "Дата", render: (g) => fmtDate(g.graded_on) }, { title: "Студент", key: "student_name" },
        { title: "Дисципліна", key: "subject_name" }, { title: "Викладач", key: "teacher_name" },
        { title: "Спроба", key: "attempt", cls: "num" }, { title: "Бал", render: (g) => scoreBar(g.score) },
        { title: "ECTS", key: "ects" }, { title: "Оцінка", render: (g) => passBadge(g.passed, g.national) },
        { title: "", render: (g) => `<button class="small danger" data-del="${g.id}" title="Видалити помилкову оцінку">✕</button>` },
      ], list)}`;
    el.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => confirmAction("Видалити оцінку? Борги та середній бал буде перераховано.", async () => {
      await Api.del(`/api/grades/${b.dataset.del}`); toast("Оцінку видалено"); App.render();
    })));
  },

  // ---------------- заборгованості ----------------
  async debts(el) {
    const status = App.param("status") || "open";
    const list = await Api.get("/api/debts" + (status === "all" ? "" : `?status=${status}`));
    el.innerHTML = `<div class="page-head"><div><h1>Академічні заборгованості</h1><div class="muted">Всього: ${list.length}</div></div>
        <div class="actions">${[["open", "Відкриті"], ["closed", "Закриті"], ["all", "Усі"]].map(([v, l]) => `<a class="btn ${v === status ? "primary" : ""}" href="#/debts?status=${v}">${l}</a>`).join("")}</div></div>
      ${table([
        { title: "Студент", render: (d) => `<a href="#/student?id=${d.student_id}">${esc(d.student_name)}</a>` }, { title: "Група", key: "group_name" },
        { title: "Дисципліна", key: "subject_name" }, { title: "Викладач", key: "teacher_name" }, { title: "Сем.", key: "semester", cls: "num" },
        { title: "Відкрито", render: (d) => fmtDate(d.opened_on) }, { title: "Закрито", render: (d) => fmtDate(d.closed_on) },
        { title: "Спроб", key: "attempts_used", cls: "num" }, { title: "Стан", render: (d) => debtBadge(d.status) },
        { title: "", render: (d) => (d.status === "open" ? `<a class="btn small" href="#/journal?id=${d.assignment_id}">Перескладання</a>` : "") },
      ], list, "Заборгованостей немає")}`;
  },

  // ---------------- розклад ----------------
  async schedule(el) {
    await Ref.load();
    const teacherId = App.param("teacher_id");
    const groupId = App.param("group_id") || (teacherId ? "" : Ref.groups[0]?.id);
    const entries = await Api.get("/api/schedule?" + query(teacherId ? { teacher_id: teacherId } : { group_id: groupId }));
    const group = Ref.groups.find((g) => String(g.id) === String(groupId));
    const teacher = Ref.teachers.find((t) => String(t.id) === String(teacherId));
    const semester = group ? group.course * 2 - 1 : 1;
    el.innerHTML = `<div class="page-head"><div><h1>Розклад занять</h1><div class="muted">${teacher ? "Викладач: " + esc(teacher.full_name) : "Група " + esc(group?.name || "")}</div></div>
        <div class="actions">${group ? '<button id="add">+ Додати пару</button><button class="primary" id="gen">⚙ Згенерувати автоматично</button>' : ""}</div></div>
      <form class="filters" id="filters">
        <div class="field"><label>Група</label><select name="group_id">${Ref.groupOpts("—").map(([v, l]) => `<option value="${v}" ${String(v) === String(groupId) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
        <div class="field"><label>або викладач</label><select name="teacher_id">${Ref.teacherOpts("—").map(([v, l]) => `<option value="${v}" ${String(v) === String(teacherId) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
        <button class="primary">Показати</button>
      </form>
      ${scheduleGrid(entries, { showGroup: !!teacher, showTeacher: !teacher, onDelete: !!group })}`;
    el.querySelector("#filters").onsubmit = (e) => {
      e.preventDefault();
      const d = Object.fromEntries(new FormData(e.target));
      location.hash = "#/schedule?" + query(d.teacher_id ? { teacher_id: d.teacher_id } : { group_id: d.group_id });
    };
    el.querySelectorAll("[data-del-entry]").forEach((b) => (b.onclick = () => confirmAction("Видалити пару з розкладу?", async () => {
      await Api.del(`/api/schedule/${b.dataset.delEntry}`); App.render();
    })));
    if (!group) return;
    el.querySelector("#gen").onclick = () => openForm({
      title: `Автогенерація розкладу для ${group.name}`, submitText: "Згенерувати",
      fields: [{ name: "semester", label: "Семестр", type: "number", min: 1, max: 12, value: semester, required: true },
        { name: "replace_existing", label: "Поточний розклад групи", type: "select", options: [["true", "замінити"], ["false", "доповнити"]] }],
      onSubmit: async (d) => {
        const res = await Api.post("/api/schedule/generate", { group_id: group.id, semester: d.semester, replace_existing: d.replace_existing === "true" });
        toast(`Розміщено пар: ${res.length}`); App.render();
      },
    });
    el.querySelector("#add").onclick = async () => {
      const assignments = await Api.get(`/api/assignments?group_id=${group.id}`);
      openForm({
        title: `Нова пара для ${group.name}`,
        fields: [
          { name: "assignment_id", label: "Дисципліна", type: "select", full: true, options: assignments.map((a) => [a.id, `${a.subject_name} — ${a.teacher_name} (${a.semester} сем.)`]) },
          { name: "day_of_week", label: "День", type: "select", options: Object.entries(DAYS) },
          { name: "pair_number", label: "Пара", type: "select", options: Object.entries(PAIRS).map(([k, v]) => [k, `${k} (${v})`]) },
          { name: "week_type", label: "Тиждень", type: "select", options: Object.entries(WEEK) },
          { name: "room", label: "Аудиторія", required: true },
          { name: "lesson_type", label: "Вид заняття", type: "select", options: [["лекція", "лекція"], ["практика", "практика"], ["лабораторна", "лабораторна"]], full: true },
        ],
        onSubmit: async (d) => {
          await Api.post("/api/schedule", { ...d, assignment_id: +d.assignment_id, day_of_week: +d.day_of_week, pair_number: +d.pair_number });
          toast("Пару додано"); App.render();
        },
      });
    };
  },

  // ---------------- налаштування ----------------
  async settings(el) {
    const s = await Api.get("/api/admin/settings");
    el.innerHTML = `<div class="page-head"><div><h1>Налаштування системи</h1><div class="muted">Змінюють поведінку стратегій та валідаторів без зміни коду</div></div></div>
      <form class="card" id="settings" style="max-width:560px">
        <div class="form-grid">
          <div class="field full"><label>Метод розрахунку середнього балу (Strategy)</label>
            <select name="gpa_strategy">${Object.entries(s.gpa_strategies).map(([k, v]) => `<option value="${k}" ${k === s.values.gpa_strategy ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></div>
          <div class="field"><label>Прохідний бал</label><input name="pass_threshold" type="number" min="1" max="100" value="${esc(s.values.pass_threshold)}"></div>
          <div class="field"><label>Максимум спроб складання</label><input name="max_attempts" type="number" min="1" max="10" value="${esc(s.values.max_attempts)}"></div>
        </div>
        <div class="actions" style="margin-top:16px"><button class="primary">Зберегти</button></div>
      </form>`;
    el.querySelector("#settings").onsubmit = async (e) => {
      e.preventDefault();
      try { await Api.put("/api/admin/settings", { values: Object.fromEntries(new FormData(e.target)) }); toast("Налаштування збережено, середній бал перераховано"); }
      catch (err) { toast(err.message, true); }
    };
  },
};

// Типові кнопки «додати / редагувати / видалити» для простих довідників.
function crudButtons(el, list, url, fields, title) {
  el.querySelector("#add").onclick = () => openForm({ title: `Додати ${title}`, fields,
    onSubmit: async (d) => { await Api.post(url, d); toast("Додано"); App.render(); } });
  el.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => {
    const x = list.find((i) => i.id === +b.dataset.edit);
    openForm({ title: `Редагувати ${title}`, fields, values: x, onSubmit: async (d) => { await Api.put(`${url}/${x.id}`, d); toast("Збережено"); App.render(); } });
  }));
  el.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => confirmAction(`Видалити ${title}?`, async () => {
    await Api.del(`${url}/${b.dataset.del}`); toast("Видалено"); App.render();
  })));
}
