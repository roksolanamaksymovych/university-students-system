// Кабінет викладача: дисципліни, журнал оцінювання, розклад, статистика.
const TeacherViews = {
  async assignments(el) {
    const [me, list] = await Promise.all([Api.get("/api/me/teacher"), Api.get("/api/me/assignments")]);
    el.innerHTML = `<div class="page-head"><div><h1>Мої дисципліни</h1><div class="muted">${esc(me.full_name)} · ${esc(me.position)}, ${esc(me.department)}</div></div></div>
      ${table([
        { title: "Дисципліна", key: "subject_name" },
        { title: "Група", key: "group_name" },
        { title: "Семестр", key: "semester", cls: "num" },
        { title: "Контроль", render: (a) => ASSESS[a.assessment_type] },
        { title: "Кредити", key: "credits", cls: "num" },
        { title: "Пар/тиждень", key: "pairs_per_week", cls: "num" },
        { title: "", render: (a) => `<a class="btn small" href="#/journal?id=${a.id}">Журнал →</a>` },
      ], list, "Вам ще не призначено дисциплін")}`;
  },

  async journal(el) {
    const id = App.param("id");
    if (!id) { location.hash = "#/"; return; }
    const j = await Api.get(`/api/assignments/${id}/journal`);
    const a = j.assignment;
    const graded = j.rows.filter((r) => r.attempts.length);
    const avg = graded.length ? graded.reduce((s, r) => s + r.final_score, 0) / graded.length : null;
    el.innerHTML = `<div class="page-head"><div><a href="javascript:history.back()">← назад</a><h1>${esc(a.subject_name)}</h1>
        <div class="muted">Група ${esc(a.group_name)} · ${a.semester} семестр · ${ASSESS[a.assessment_type]} · прохідний бал ${j.pass_threshold} · спроб: ${j.max_attempts}</div></div></div>
      ${tiles([
        { label: "Студентів", value: j.rows.length },
        { label: "Оцінено", value: graded.length },
        { label: "Склали", value: j.rows.filter((r) => r.passed).length },
        { label: "Середній бал", value: fmt(avg, 1) },
      ])}
      ${table([
        { title: "Студент", render: (r) => `${esc(r.student_name)}<div class="muted">${esc(r.record_book)}</div>` },
        { title: "Статус", render: (r) => statusBadge(r.status) },
        { title: "Спроби", render: (r) => r.attempts.map((g) => `<span class="badge ${g.passed ? "good" : "critical"}" title="${fmtDate(g.graded_on)}">${g.attempt}: ${g.score} ${g.ects}</span>`).join(" ") || '<span class="muted">—</span>' },
        { title: "Підсумок", render: (r) => (r.attempts.length ? passBadge(r.passed, r.attempts[r.attempts.length - 1].national) : '<span class="muted">не оцінено</span>') },
        { title: "Виставити оцінку", render: (r) => (r.can_grade
            ? `<form class="grade-form" data-student="${r.student_id}" style="display:flex;gap:6px"><input class="score-input" type="number" min="0" max="100" required placeholder="0–100"><button class="primary small">${r.attempts.length ? "Перескласти" : "Зберегти"}</button></form>`
            : `<span class="muted">${r.passed ? "складено" : r.status === "expelled" ? "відрахований" : "ліміт спроб"}</span>`) },
      ], j.rows)}`;
    el.querySelectorAll(".grade-form").forEach((f) => (f.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const g = await Api.post("/api/grades", { student_id: +f.dataset.student, assignment_id: +id, score: +f.querySelector("input").value });
        toast(`Збережено: ${g.score} (${g.ects}, ${g.national})`);
        App.render();
      } catch (err) { toast(err.message, true); }
    }));
  },

  async schedule(el) {
    const entries = await Api.get("/api/me/schedule");
    el.innerHTML = `<div class="page-head"><h1>Мій розклад</h1></div>${scheduleGrid(entries, { showGroup: true, showTeacher: false })}`;
  },

  async stats(el) {
    const list = await Api.get("/api/me/assignments");
    const journals = await Promise.all(list.map((a) => Api.get(`/api/assignments/${a.id}/journal`)));
    const rows = journals.map((j) => {
      const graded = j.rows.filter((r) => r.attempts.length);
      return {
        subject: j.assignment.subject_name, group: j.assignment.group_name, semester: j.assignment.semester,
        students: j.rows.length, graded: graded.length,
        avg: graded.length ? graded.reduce((s, r) => s + r.final_score, 0) / graded.length : null,
        passRate: graded.length ? (100 * graded.filter((r) => r.passed).length) / graded.length : null,
        debts: graded.filter((r) => !r.passed).length,
      };
    });
    el.innerHTML = `<div class="page-head"><h1>Статистика моїх груп</h1></div>
      ${table([
        { title: "Дисципліна", key: "subject" }, { title: "Група", key: "group" }, { title: "Семестр", key: "semester", cls: "num" },
        { title: "Студентів", key: "students", cls: "num" }, { title: "Оцінено", key: "graded", cls: "num" },
        { title: "Середній бал", render: (r) => scoreBar(r.avg) },
        { title: "Склали, %", render: (r) => fmt(r.passRate, 1), cls: "num" },
        { title: "Не склали", key: "debts", cls: "num" },
      ], rows)}`;
  },
};
