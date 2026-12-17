// Кабінет студента: профіль, залікова книжка, борги, розклад, сповіщення.
const StudentViews = {
  async dashboard(el) {
    const t = await Api.get("/api/me/transcript");
    const s = t.student;
    const open = t.debts.filter((d) => d.status === "open");
    el.innerHTML = `
      <div class="page-head"><div><h1>${esc(s.full_name)}</h1><div class="muted">${esc(s.faculty_name)} · ${esc(s.specialty_name)} · група ${esc(s.group_name)}, ${s.course} курс</div></div>${statusBadge(s.status)}</div>
      ${tiles([
        { label: "Середній бал", value: fmt(t.gpa, 2), hint: t.gpa_method },
        { label: "Набрано кредитів ЄКТС", value: fmt(t.earned_credits) },
        { label: "Складено дисциплін", value: new Set(t.grades.filter((g) => g.passed).map((g) => g.assignment_id)).size },
        { label: "Відкриті заборгованості", value: open.length },
      ])}
      <div class="two-col">
        <div class="card"><h2 style="margin-top:0">Профіль</h2>
          <table><tbody>
            <tr><th>№ залікової книжки</th><td>${esc(s.record_book)}</td></tr>
            <tr><th>Email</th><td>${esc(s.email || "—")}</td></tr>
            <tr><th>Телефон</th><td>${esc(s.phone || "—")}</td></tr>
            <tr><th>Факультет</th><td>${esc(s.faculty_name)}</td></tr>
            <tr><th>Спеціальність</th><td>${esc(s.specialty_name)}</td></tr>
          </tbody></table></div>
        <div class="card"><h2 style="margin-top:0">Заборгованості</h2>
          ${open.length ? open.map((d) => `<div class="notif">${debtBadge(d.status)} <b>${esc(d.subject_name)}</b><div class="time">${esc(d.teacher_name)} · спроб використано: ${d.attempts_used}</div></div>`).join("") : '<div class="muted">Заборгованостей немає 🎉</div>'}
        </div>
      </div>`;
  },

  async grades(el) {
    const t = await Api.get("/api/me/transcript");
    const bySem = {};
    t.grades.forEach((g) => (bySem[g.semester] = bySem[g.semester] || []).push(g));
    const cols = [
      { title: "Дисципліна", key: "subject_name" },
      { title: "Контроль", render: (g) => ASSESS[g.assessment_type] },
      { title: "Кредити", key: "credits", cls: "num" },
      { title: "Викладач", key: "teacher_name" },
      { title: "Спроба", key: "attempt", cls: "num" },
      { title: "Бал", render: (g) => scoreBar(g.score) },
      { title: "ECTS", key: "ects" },
      { title: "Оцінка", render: (g) => passBadge(g.passed, g.national) },
      { title: "Дата", render: (g) => fmtDate(g.graded_on) },
    ];
    el.innerHTML = `<div class="page-head"><div><h1>Залікова книжка</h1><div class="muted">Середній бал: <b>${fmt(t.gpa, 2)}</b> (${esc(t.gpa_method)})</div></div></div>
      ${Object.keys(bySem).length ? Object.keys(bySem).sort((a, b) => a - b).map((sem) => `<h2>${sem} семестр</h2>${table(cols, bySem[sem])}`).join("") : '<div class="card empty">Оцінок ще немає</div>'}`;
  },

  async schedule(el) {
    const entries = await Api.get("/api/me/schedule");
    el.innerHTML = `<div class="page-head"><h1>Розклад занять</h1></div>${scheduleGrid(entries)}`;
  },

  async notifications(el) {
    const list = await Api.get("/api/me/notifications");
    el.innerHTML = `<div class="page-head"><h1>Сповіщення</h1><button id="read-all">Позначити всі прочитаними</button></div>
      <div class="card">${list.length ? list.map((n) => `<div class="notif ${n.is_read ? "" : "unread"}">${esc(n.message)}<div class="time">${new Date(n.created_at).toLocaleString("uk-UA")}</div></div>`).join("") : '<div class="muted">Сповіщень немає</div>'}</div>`;
    el.querySelector("#read-all").onclick = async () => { await Api.post("/api/me/notifications/read"); App.render(); };
  },
};
