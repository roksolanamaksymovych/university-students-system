// Маршрутизація SPA (hash-router) та меню для кожної ролі.
const App = {
  menus: {
    student: [
      ["Кабінет", [["#/", "Головна", () => StudentViews.dashboard], ["#/grades", "Залікова книжка", () => StudentViews.grades],
        ["#/schedule", "Розклад", () => StudentViews.schedule], ["#/notifications", "Сповіщення", () => StudentViews.notifications]]],
    ],
    teacher: [
      ["Кабінет викладача", [["#/", "Мої дисципліни", () => TeacherViews.assignments], ["#/journal", "Журнал оцінювання", () => TeacherViews.journal],
        ["#/schedule", "Мій розклад", () => TeacherViews.schedule], ["#/stats", "Статистика", () => TeacherViews.stats]]],
      ["Аналітика", [["#/reports", "Звіти", () => ReportViews.reports]]],
    ],
    admin: [
      ["Огляд", [["#/", "Панель деканату", () => AdminViews.dashboard]]],
      ["Облік", [["#/students", "Студенти", () => AdminViews.students], ["#/student", "Картка студента", () => AdminViews.student],
        ["#/teachers", "Викладачі", () => AdminViews.teachers], ["#/subjects", "Предмети", () => AdminViews.subjects],
        ["#/structure", "Факультети та групи", () => AdminViews.structure]]],
      ["Навчальний процес", [["#/assignments", "Навчальні доручення", () => AdminViews.assignments], ["#/journal", "Журнал", () => AdminViews.journal],
        ["#/grades", "Оцінки", () => AdminViews.grades], ["#/debts", "Заборгованості", () => AdminViews.debts],
        ["#/schedule", "Розклад", () => AdminViews.schedule]]],
      ["Аналітика", [["#/reports", "Звіти", () => ReportViews.reports]]],
      ["Система", [["#/settings", "Налаштування", () => AdminViews.settings]]],
    ],
  },

  hidden: ["#/student", "#/journal"],

  param(name) {
    return new URLSearchParams(location.hash.split("?")[1] || "").get(name);
  },

  routes() {
    const map = {};
    (this.menus[Api.user.role] || []).forEach(([, items]) => items.forEach(([hash, , view]) => (map[hash] = view)));
    return map;
  },

  renderLogin() {
    document.getElementById("app").innerHTML = `
      <div class="login"><div class="card">
        <h1>Облік студентів ВНЗ</h1><div class="muted">Увійдіть до системи</div>
        <form id="login-form">
          <div class="field"><label>Логін</label><input name="username" required autofocus></div>
          <div class="field"><label>Пароль</label><input name="password" type="password" required></div>
          <button class="primary" type="submit">Увійти</button>
        </form>
        <div class="demo muted">Демо-доступ:<br>адміністратор — <code>admin</code> / <code>admin123</code><br>
          викладач — <code>petrenko</code> / <code>teacher123</code><br>студент — <code>pz250101</code> / <code>student123</code></div>
      </div></div>`;
    document.getElementById("login-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Api.login(e.target.username.value, e.target.password.value);
        location.hash = "#/"; this.render();
      } catch (err) { toast(err.message, true); }
    };
  },

  async render() {
    if (!Api.token || !Api.user) return this.renderLogin();
    const routes = this.routes();
    const path = location.hash.split("?")[0] || "#/";
    const view = (routes[path] || routes["#/"])();
    const roleTitle = { admin: "Адміністратор", teacher: "Викладач", student: "Студент" }[Api.user.role];
    document.getElementById("app").innerHTML = `
      <div class="layout">
        <nav class="sidebar">
          <div class="brand">Облік студентів ВНЗ<small>${roleTitle}</small></div>
          ${this.menus[Api.user.role].map(([section, items]) => `<div class="section">${section}</div>` +
            items.filter(([hash]) => !this.hidden.includes(hash)).map(([hash, title]) => `<a href="${hash}" class="${hash === path ? "active" : ""}">${title}</a>`).join("")).join("")}
          <div class="user">${esc(Api.user.display_name)}<br><span style="opacity:.7">${esc(Api.user.username)}</span>
            <button id="logout">Вийти</button></div>
        </nav>
        <main class="content" id="view"><div class="muted">Завантаження…</div></main>
      </div>`;
    document.getElementById("logout").onclick = () => Api.logout();
    try { await view(document.getElementById("view")); }
    catch (err) { document.getElementById("view").innerHTML = `<div class="card empty">${esc(err.message)}</div>`; }
  },
};

window.addEventListener("hashchange", () => App.render());
App.render();
