// Спільні UI-утиліти: екранування, таблиці, бейджі, модальні форми, повідомлення.
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v, d = 1) => (v === null || v === undefined || v === "" ? "—" : typeof v === "number" ? v.toFixed(Number.isInteger(v) ? 0 : d) : esc(v));
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString("uk-UA") : "—");
const DAYS = { 1: "Понеділок", 2: "Вівторок", 3: "Середа", 4: "Четвер", 5: "П'ятниця" };
const PAIRS = { 1: "08:30–09:50", 2: "10:05–11:25", 3: "11:40–13:00", 4: "13:15–14:35", 5: "14:50–16:10", 6: "16:25–17:45" };
const WEEK = { all: "щотижня", odd: "чисельник", even: "знаменник" };
const ASSESS = { exam: "іспит", credit: "залік" };

const STATUS_BADGE = {
  active: ["good", "✓ навчається"],
  debtor: ["warning", "! має борги"],
  expelled: ["critical", "✕ відрахований"],
};
const statusBadge = (s) => { const [cls, text] = STATUS_BADGE[s] || ["neutral", s]; return `<span class="badge ${cls}">${text}</span>`; };
const passBadge = (passed, text) => `<span class="badge ${passed ? "good" : "critical"}">${passed ? "✓" : "✕"} ${esc(text)}</span>`;
const debtBadge = (st) => (st === "open" ? '<span class="badge warning">! відкрита</span>' : '<span class="badge good">✓ закрита</span>');

// Горизонтальна смуга величини (бал 0–100) — одна серія, одна гама, значення завжди підписане.
function scoreBar(value, max = 100) {
  if (value === null || value === undefined) return '<span class="muted">—</span>';
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return `<div class="bar" title="${fmt(value)} з ${max}"><div class="track"><div class="fill" style="width:${pct}%"></div></div><span class="v">${fmt(value)}</span></div>`;
}

function tiles(items) {
  return `<div class="tiles">${items.map((t) => `
    <div class="tile"><div class="label">${esc(t.label)}</div><div class="value ${t.text ? "text" : ""}">${t.value ?? "—"}</div>${t.hint ? `<div class="hint">${esc(t.hint)}</div>` : ""}</div>`).join("")}</div>`;
}

// columns: [{title, key | render(row), cls}]
function table(columns, rows, empty = "Даних немає") {
  if (!rows.length) return `<div class="card empty">${esc(empty)}</div>`;
  return `<div class="card table-wrap" style="padding:0"><table><thead><tr>${columns.map((c) => `<th class="${c.cls || ""}">${esc(c.title)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${columns.map((c) => `<td class="${c.cls || ""}">${c.render ? c.render(r) : fmt(r[c.key])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function toast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message; el.className = "toast show" + (isError ? " error" : "");
  clearTimeout(el._t); el._t = setTimeout(() => (el.className = "toast"), 3500);
}

// Модальна форма. fields: [{name, label, type, options:[[value,label]], required, full, value}]
function openForm({ title, fields, values = {}, submitText = "Зберегти", onSubmit }) {
  const root = document.getElementById("modal-root");
  const input = (f) => {
    const v = values[f.name] ?? f.value ?? "";
    if (f.type === "select") {
      return `<select name="${f.name}" ${f.required ? "required" : ""}>${f.options.map(([val, lab]) => `<option value="${esc(val)}" ${String(val) === String(v) ? "selected" : ""}>${esc(lab)}</option>`).join("")}</select>`;
    }
    return `<input name="${f.name}" type="${f.type || "text"}" value="${esc(v)}" ${f.required ? "required" : ""} ${f.step ? `step="${f.step}"` : ""} ${f.min !== undefined ? `min="${f.min}"` : ""} ${f.max !== undefined ? `max="${f.max}"` : ""} ${f.placeholder ? `placeholder="${esc(f.placeholder)}"` : ""}>`;
  };
  root.innerHTML = `<div class="modal-backdrop"><form class="modal"><h3>${esc(title)}</h3>
    <div class="form-grid">${fields.map((f) => `<div class="field ${f.full ? "full" : ""}"><label>${esc(f.label)}</label>${input(f)}</div>`).join("")}</div>
    <div class="actions"><button type="button" data-close>Скасувати</button><button class="primary" type="submit">${esc(submitText)}</button></div></form></div>`;
  const close = () => (root.innerHTML = "");
  root.querySelector("[data-close]").onclick = close;
  root.querySelector(".modal-backdrop").onclick = (e) => { if (e.target.classList.contains("modal-backdrop")) close(); };
  root.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    const data = {};
    for (const f of fields) {
      let v = e.target.elements[f.name].value;
      if (f.type === "number") v = v === "" ? null : Number(v);
      else if (v === "" && !f.required) v = null;
      data[f.name] = v;
    }
    try { await onSubmit(data); close(); } catch (err) { toast(err.message, true); }
  };
}

async function confirmAction(message, action) {
  if (!confirm(message)) return;
  try { await action(); } catch (err) { toast(err.message, true); }
}

// Сітка розкладу (дні × пари). onDelete — опційно для адміністратора.
function scheduleGrid(entries, { showGroup = false, showTeacher = true, onDelete = false } = {}) {
  const maxPair = Math.max(4, ...entries.map((e) => e.pair_number));
  let html = '<div class="schedule"><div class="head"></div>' + Object.values(DAYS).map((d) => `<div class="head">${d}</div>`).join("");
  for (let p = 1; p <= maxPair; p++) {
    html += `<div class="head">${p} пара<br><span class="muted">${PAIRS[p]}</span></div>`;
    for (let d = 1; d <= 5; d++) {
      const here = entries.filter((e) => e.day_of_week === d && e.pair_number === p);
      html += `<div class="slot">${here.map((e) => `<div class="lesson">${onDelete ? `<button class="x" data-del-entry="${e.id}" title="Видалити">✕</button>` : ""}
        <b>${esc(e.subject_name)}</b>${esc(e.lesson_type)} · ауд. ${esc(e.room)}${e.week_type !== "all" ? ` · ${WEEK[e.week_type]}` : ""}
        ${showGroup ? `<div>${esc(e.group_name)}</div>` : ""}${showTeacher ? `<div class="muted">${esc(e.teacher_name)}</div>` : ""}</div>`).join("")}</div>`;
    }
  }
  return html + "</div>";
}

const options = (list, valueKey, labelFn, emptyLabel) =>
  (emptyLabel !== undefined ? [["", emptyLabel]] : []).concat(list.map((x) => [x[valueKey], labelFn(x)]));
