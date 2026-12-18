// Звіти: успішність за групами/курсами, статистика викладачів, академічні борги. Експорт CSV/JSON.
const REPORT_FILTERS = {
  "group-performance": ["faculty_id", "course", "semester"],
  "course-performance": ["faculty_id", "semester"],
  "teacher-statistics": ["semester"],
  "academic-debts": ["group_id", "status"],
};
// колонки, що показуються смугою величини (бал 0–100)
const SCORE_COLUMNS = ["avg_score", "avg_gpa"];

const ReportViews = {
  async reports(el) {
    await Ref.load();
    const list = await Api.get("/api/reports");
    const code = App.param("code") || list[0].code;
    const params = {};
    (REPORT_FILTERS[code] || []).forEach((k) => (params[k] = App.param(k) || ""));
    const r = await Api.get(`/api/reports/${code}?` + query(params));

    const filterField = (k) => {
      const v = params[k];
      const sel = (opts) => `<select name="${k}">${opts.map(([val, l]) => `<option value="${esc(val)}" ${String(val) === String(v) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
      const controls = {
        faculty_id: ["Факультет", sel(Ref.facultyOpts("усі"))],
        course: ["Курс", sel([["", "усі"], ...[1, 2, 3, 4, 5, 6].map((c) => [c, c + " курс"])])],
        semester: ["Семестр", `<input name="semester" type="number" min="1" max="12" value="${esc(v)}" style="width:90px" placeholder="усі">`],
        group_id: ["Група", sel(Ref.groupOpts("усі"))],
        status: ["Стан", sel([["open", "відкриті"], ["closed", "закриті"], ["all", "усі"]])],
      };
      const [label, html] = controls[k];
      return `<div class="field"><label>${label}</label>${html}</div>`;
    };

    const columns = r.columns.map((c) => ({
      title: c.title,
      cls: SCORE_COLUMNS.includes(c.key) ? "" : typeof r.rows[0]?.[c.key] === "number" ? "num" : "",
      render: SCORE_COLUMNS.includes(c.key) ? (row) => scoreBar(row[c.key]) : undefined,
      key: c.key,
    }));

    el.innerHTML = `<div class="page-head"><div><h1>Звіти</h1><div class="muted">Сформовано ${new Date(r.generated_at).toLocaleString("uk-UA")}</div></div>
        <div class="actions"><button id="csv">⬇ CSV</button><button id="json">⬇ JSON</button></div></div>
      <div class="filters">${list.map((x) => `<a class="btn ${x.code === code ? "primary" : ""}" href="#/reports?code=${x.code}">${esc(x.title)}</a>`).join("")}</div>
      <h2>${esc(r.title)}</h2>
      <form class="filters" id="filters">${(REPORT_FILTERS[code] || []).map(filterField).join("")}<button class="primary">Сформувати</button></form>
      ${tiles(Object.entries(r.summary).map(([label, value]) => ({ label, value: typeof value === "number" ? fmt(value, 2) : esc(value ?? "—"), text: typeof value === "string" && value.length > 6 })))}
      ${table(columns, r.rows, "За вибраними параметрами даних немає")}`;

    el.querySelector("#filters").onsubmit = (e) => {
      e.preventDefault();
      location.hash = "#/reports?" + query({ code, ...Object.fromEntries(new FormData(e.target)) });
    };
    const exp = (fmtName) => Api.download(`/api/reports/${code}/export?` + query({ format: fmtName, ...params }), `${code}.${fmtName}`).catch((err) => toast(err.message, true));
    el.querySelector("#csv").onclick = () => exp("csv");
    el.querySelector("#json").onclick = () => exp("json");
  },
};
