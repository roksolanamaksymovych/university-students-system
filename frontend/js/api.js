// Тонкий клієнт REST API: додає токен, розбирає помилки.
const Api = {
  token: localStorage.getItem("token"),
  user: JSON.parse(localStorage.getItem("user") || "null"),

  async request(method, url, body) {
    const headers = { "Content-Type": "application/json" };
    if (this.token) headers.Authorization = "Bearer " + this.token;
    const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined });
    if (res.status === 401 && this.token) { this.logout(); throw new Error("Сесія завершилась, увійдіть знову"); }
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      let msg = data.detail || res.statusText;
      if (Array.isArray(msg)) msg = msg.map((e) => `${e.loc.slice(-1)[0]}: ${e.msg}`).join("; ");
      throw new Error(msg);
    }
    return data;
  },
  get(url) { return this.request("GET", url); },
  post(url, body) { return this.request("POST", url, body || {}); },
  put(url, body) { return this.request("PUT", url, body); },
  del(url) { return this.request("DELETE", url); },

  async login(username, password) {
    const data = await this.post("/api/auth/login", { username, password });
    this.token = data.access_token; this.user = data.user;
    localStorage.setItem("token", this.token);
    localStorage.setItem("user", JSON.stringify(this.user));
    return this.user;
  },
  logout() {
    this.token = null; this.user = null;
    localStorage.removeItem("token"); localStorage.removeItem("user");
    location.hash = "#/login"; App.render();
  },
  async download(url, filename) {
    const res = await fetch(url, { headers: { Authorization: "Bearer " + this.token } });
    if (!res.ok) throw new Error("Не вдалося завантажити файл");
    const blob = await res.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = filename; a.click();
    URL.revokeObjectURL(a.href);
  },
};
