"""GPGC Miran Shah CMS - MVP (Single-file Python + HTML5 + CSS + JS, no installs).
Run:  python app.py            then open http://127.0.0.1:8000
Add an admin or reset a password:  python app.py user
"""
import getpass, hashlib, hmac, json, secrets, sqlite3, sys, time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB = Path(__file__).with_name("cms.db")
SESSIONS, FAILS = {}, {}
TABLES = {  # table: editable columns
    "departments": ["name"],
    "courses": ["code", "title", "department"],
    "students": ["roll_no", "name", "department", "semester"],
    "attendance": ["date", "roll_no", "course", "status"],
    "fees": ["roll_no", "amount", "due_date", "status"],
}

def query(sql, args=()):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    try:
        with con:
            return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()

def make_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()

def save_user():
    name = input("Username: ").strip().lower()
    password = getpass.getpass("Password (8+ characters): ")
    if not name or len(password) < 8:
        sys.exit("Username khali hai ya password 8 characters se chhota hai.")
    salt = secrets.token_hex(16)
    query("INSERT OR REPLACE INTO users VALUES (?,?,?)", (name, salt, make_hash(password, salt)))
    print("Saved:", name)

def setup():
    query("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, salt TEXT, hash TEXT)")
    for table, cols in TABLES.items():
        query(f"CREATE TABLE IF NOT EXISTS {table} (id INTEGER PRIMARY KEY, {', '.join(c + ' TEXT' for c in cols)})")

HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>GPGC Miran Shah CMS</title>
  <link rel="stylesheet" href="/styles.css">
</head>
<body>
  <section id="login" class="auth-layout">
    <header class="hero">
      <div>
        <div class="brand">
          <div class="mark" aria-hidden="true">MS</div>
          <div>
            <strong>GPGC Miran Shah</strong>
            <div class="brand-sub">College Management System</div>
          </div>
        </div>
        <p class="pill">Academic Portal</p>
        <h1>Government Post Graduate College Miran Shah</h1>
        <p class="hero-copy">Attendance, fees and student records in one place.</p>
      </div>
      <div class="stats">
        <article class="stat">
          <strong>5</strong>
          <span>Core Modules</span>
        </article>
        <article class="stat">
          <strong>Live</strong>
          <span>SQLite Records</span>
        </article>
      </div>
    </header>

    <main class="side">
      <form class="card" id="signin">
        <h2>Welcome back</h2>
        <p class="sub">Sign in to access your college workspace.</p>
        <label>
          Username
          <input name="username" autocomplete="username" required>
        </label>
        <label>
          Password
          <span class="pw">
            <input id="pw" name="password" type="password" autocomplete="current-password" required>
            <button type="button" class="eye" id="togglePw" aria-label="Show password">Show</button>
          </span>
        </label>
        <button type="submit" class="submit">Sign in to Portal &rarr;</button>
        <p id="msg" role="alert"></p>
        <p class="foot">Trouble signing in? Contact the college administration.</p>
      </form>
    </main>
  </section>

  <div id="app" hidden>
    <header class="topbar">
      <strong id="who"></strong>
      <button type="button" id="logout">Logout</button>
    </header>
    <nav id="nav" aria-label="Modules"></nav>
    <main class="workspace">
      <h2 id="title"></h2>
      <p id="note" role="alert"></p>
      <form id="add"></form>
      <div class="wrap">
        <table id="list"></table>
      </div>
    </main>
  </div>

  <script src="/app.js" defer></script>
</body>
</html>"""

CSS = """* { box-sizing: border-box; }
body { margin: 0; font-family: "Plus Jakarta Sans", "Segoe UI", sans-serif; background: #f8fafc; color: #0f172a; }
[hidden] { display: none !important; }
.auth-layout { display: flex; flex-wrap: wrap; min-height: 100vh; padding: 18px; gap: 18px; background: #f8fafc; }
.hero { flex: 1 1 380px; padding: 44px 38px; color: #fff; border-radius: 28px; display: flex; flex-direction: column; justify-content: space-between; background: linear-gradient(145deg, #450a0a, #991b1b, #be123c); box-shadow: 0 24px 60px rgba(127, 29, 29, 0.22); }
.brand { display: flex; align-items: center; gap: 12px; }
.brand-sub { font-size: 0.88rem; opacity: 0.85; }
.mark { width: 46px; height: 46px; border-radius: 14px; display: grid; place-items: center; font-weight: 800; letter-spacing: 0.04em; background: rgba(255, 255, 255, 0.16); border: 1px solid rgba(255, 255, 255, 0.28); }
.pill { display: inline-flex; align-items: center; width: fit-content; padding: 6px 14px; border-radius: 999px; font-size: 0.85rem; background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.24); margin: 24px 0 18px; }
.hero h1 { font-size: clamp(2.1rem, 3.4vw, 3.1rem); line-height: 1.08; margin: 0 0 14px; max-width: 12em; }
.hero-copy { margin: 0; color: rgba(255, 255, 255, 0.88); font-size: 1.02rem; max-width: 34em; }
.stats { display: grid; grid-template-columns: repeat(2, minmax(120px, 1fr)); gap: 14px; margin-top: 28px; }
.stat { padding: 16px 18px; border-radius: 18px; background: rgba(255, 255, 255, 0.12); border: 1px solid rgba(255, 255, 255, 0.2); }
.stat strong { display: block; font-size: 1.5rem; }
.stat span { font-size: 0.88rem; color: rgba(255, 255, 255, 0.82); }
.side { flex: 1 1 360px; display: grid; place-items: center; padding: 16px; }
.card { background: #fff; border: 1px solid #e2e8f0; border-radius: 24px; padding: 30px; width: 100%; max-width: 400px; box-shadow: 0 18px 40px rgba(15, 23, 42, 0.06); }
.card h2 { margin: 0 0 6px; font-size: 1.65rem; }
.sub { margin: 0 0 22px; color: #64748b; font-size: 0.94rem; }
label { display: block; font-size: 0.9rem; font-weight: 600; color: #334155; }
input, select { display: block; width: 100%; padding: 11px 12px; margin: 6px 0 16px; border: 1px solid #cbd5e1; border-radius: 10px; font: inherit; background: #f8fafc; }
input:focus, select:focus { outline: none; border-color: #b91c1c; background: #fff; box-shadow: 0 0 0 3px rgba(185, 28, 28, 0.12); }
.pw { position: relative; }
.pw input { padding-right: 68px; }
.eye { position: absolute; right: 8px; top: 50%; transform: translateY(-50%); background: transparent; color: #64748b; padding: 6px 8px; border-radius: 8px; box-shadow: none; }
.eye:hover { background: #f1f5f9; color: #0f172a; }
button { border: 0; border-radius: 10px; padding: 11px 16px; font: inherit; font-weight: 600; cursor: pointer; color: #fff; background: linear-gradient(90deg, #991b1b, #dc2626); box-shadow: 0 10px 24px rgba(185, 28, 28, 0.22); }
button:hover { filter: brightness(1.05); }
.submit { width: 100%; }
.foot { margin: 18px 0 0; text-align: center; color: #64748b; font-size: 0.85rem; }
.topbar { display: flex; justify-content: space-between; align-items: center; padding: 14px 22px; background: linear-gradient(90deg, #450a0a, #991b1b); color: #fff; }
nav { display: flex; flex-wrap: wrap; gap: 8px; padding: 16px 22px; }
nav button[aria-current] { outline: 3px solid #991b1b; outline-offset: 2px; }
.workspace { padding: 0 22px 40px; }
.wrap { overflow-x: auto; border-radius: 14px; border: 1px solid #e2e8f0; background: #fff; }
table { border-collapse: collapse; width: 100%; background: #fff; }
th { background: #fef2f2; color: #7f1d1d; }
th, td { border: 1px solid #e2e8f0; padding: 10px 12px; text-align: left; }
#add { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; align-items: start; }
#add input { width: 180px; margin: 0; }
#msg, #note { color: #b91c1c; min-height: 1.2em; }
"""

JS = """const $ = (id) => document.getElementById(id);
let tables = {};
let current = "students";
$("togglePw").onclick = () => {
  const isPw = $("pw").type === "password";
  $("pw").type = isPw ? "text" : "password";
  $("togglePw").textContent = isPw ? "Hide" : "Show";
};
async function api(path, data) {
  const opts = data ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) } : {};
  const res = await fetch(path, opts);
  const out = await res.json();
  if (res.status === 401 && path !== "/api/login") showLogin();
  if (!res.ok) throw new Error(out.error);
  return out;
}
function showLogin() { $("app").hidden = true; $("login").hidden = false; }
function el(tag, text) { const e = document.createElement(tag); e.textContent = text; return e; }
async function start() {
  try {
    const me = await api("/api/me");
    tables = me.tables;
    $("who").textContent = "Login successful. Welcome, " + me.user;
    $("login").hidden = true; $("app").hidden = false;
    await show(current);
  } catch { showLogin(); }
}
async function show(name) {
  current = name; $("note").textContent = "";
  const all = {};
  for (const t in tables) all[t] = await api("/api/" + t);
  $("nav").replaceChildren(...Object.keys(tables).map((t) => {
    const b = el("button", `${t} (${all[t].length})`);
    b.type = "button";
    if (t === name) b.setAttribute("aria-current", "page");
    b.onclick = () => show(t);
    return b;
  }));
  $("title").textContent = name;
  const addBtn = el("button", "Add");
  addBtn.type = "submit";
  $("add").replaceChildren(...tables[name].map((c) => {
    const i = document.createElement("input");
    i.name = c; i.required = true; i.placeholder = c.replace("_", " ");
    if (c.includes("date")) { i.type = "date"; i.title = i.placeholder; }
    return i;
  }), addBtn);
  const head = document.createElement("tr");
  head.append(...tables[name].map((c) => el("th", c.replace("_", " "))), el("th", ""));
  $("list").replaceChildren(head, ...all[name].map((row) => {
    const tr = document.createElement("tr"), td = document.createElement("td"), del = el("button", "Delete");
    del.type = "button";
    let sure = false;
    del.onclick = async () => {
      if (!sure) { sure = true; del.textContent = "Confirm delete"; return; }
      await api("/api/delete", { table: name, id: row.id });
      show(name);
    };
    td.append(del);
    tr.append(...tables[name].map((c) => el("td", row[c])), td);
    return tr;
  }));
}
$("signin").onsubmit = async (e) => {
  e.preventDefault(); $("msg").textContent = "";
  try { await api("/api/login", Object.fromEntries(new FormData(e.target))); e.target.reset(); start(); }
  catch (err) { $("msg").textContent = err.message; }
};
$("add").onsubmit = async (e) => {
  e.preventDefault();
  try { await api("/api/" + current, Object.fromEntries(new FormData(e.target))); show(current); }
  catch (err) { $("note").textContent = err.message; }
};
$("logout").onclick = async () => { await api("/api/logout", {}); showLogin(); };
start();
"""

ASSETS = {
    "/": (HTML, "text/html"),
    "/styles.css": (CSS, "text/css"),
    "/app.js": (JS, "application/javascript"),
}

class Handler(BaseHTTPRequestHandler):
    def send(self, body, code=200, cookie=None, kind="application/json"):
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if cookie is not None:
            self.send_header("Set-Cookie", f"sid={cookie}; HttpOnly; SameSite=Strict; Path=/")
        self.end_headers()
        self.wfile.write(data)

    def session(self):
        morsel = SimpleCookie(self.headers.get("Cookie", "")).get("sid")
        sid = morsel.value if morsel else ""
        user, expires = SESSIONS.get(sid, (None, 0))
        return sid, user if expires > time.time() else None

    def do_GET(self):
        if self.path in ASSETS:
            body, kind = ASSETS[self.path]
            return self.send(body, kind=kind)
        _, user = self.session()
        if not user:
            return self.send({"error": "Please sign in."}, 401)
        name = self.path.removeprefix("/api/")
        if name == "me":
            return self.send({"user": user, "tables": TABLES})
        if name in TABLES:
            return self.send(query(f"SELECT * FROM {name} ORDER BY id DESC"))
        self.send({"error": "Not found"}, 404)

    def do_POST(self):
        if self.headers.get("Content-Type") != "application/json":
            return self.send({"error": "JSON only"}, 400)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 <= size <= 10_000:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            return self.send({"error": "Invalid request"}, 400)
        if self.path == "/api/login":
            return self.login(data)
        sid, user = self.session()
        if not user:
            return self.send({"error": "Please sign in."}, 401)
        if self.path == "/api/logout":
            SESSIONS.pop(sid, None)
            return self.send({}, cookie="; Max-Age=0")
        if self.path == "/api/delete" and data.get("table") in TABLES:
            query(f"DELETE FROM {data['table']} WHERE id=?", (str(data.get("id")),))
            return self.send({})
        name = self.path.removeprefix("/api/")
        if name in TABLES:
            values = [str(data.get(c, "")).strip() for c in TABLES[name]]
            if not all(values):
                return self.send({"error": "Fill in every field."}, 400)
            query(f"INSERT INTO {name} ({','.join(TABLES[name])}) VALUES ({','.join('?' * len(values))})", values)
            return self.send({})
        self.send({"error": "Not found"}, 404)

    def login(self, data):
        name = str(data.get("username", "")).strip().lower()
        count, since = FAILS.get(name, (0, 0))
        if time.time() - since > 300:
            count = 0
        if count >= 5:
            return self.send({"error": "Too many attempts. Try again in 5 minutes."}, 429)
        rows = query("SELECT * FROM users WHERE username=?", (name,))
        if rows and hmac.compare_digest(make_hash(str(data.get("password", "")), rows[0]["salt"]), rows[0]["hash"]):
            FAILS.pop(name, None)
            sid = secrets.token_urlsafe(32)
            SESSIONS[sid] = (name, time.time() + 3600)
            return self.send({}, cookie=sid)
        FAILS[name] = (count + 1, time.time())
        self.send({"error": "Wrong username or password."}, 401)

if __name__ == "__main__":
    setup()
    if "user" in sys.argv or not query("SELECT 1 FROM users"):
        save_user()
    if "user" not in sys.argv:
        print("Open http://127.0.0.1:8000")
        ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
