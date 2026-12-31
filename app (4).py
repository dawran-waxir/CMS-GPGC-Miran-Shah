"""GPGC Miran Shah CMS - MVP (Python + HTML + CSS + JavaScript, no installs).
Run:  python app.py            then open http://localhost:8000
Add an admin or reset a password:  python app.py user
"""
import getpass, hashlib, hmac, json, secrets, smtplib, sqlite3, ssl, sys, threading, time
from email.message import EmailMessage
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB = Path(__file__).with_name("cms.db")
SESSIONS, FAILS = {}, {}
MAIL = Path(__file__).with_name("mail.json")  # {"email": "...@gmail.com", "app_password": "..."}
CODES = {}  # email: [code, expires, wrong tries, sent at]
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

def send_code(to, code):
    try:
        cfg = json.loads(MAIL.read_text(encoding="utf-8"))
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = "CMS password reset code", cfg["email"], to
        msg.set_content(f"Your reset code is {code}. It expires in 10 minutes.")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as smtp:
            smtp.login(cfg["email"], cfg["app_password"])
            smtp.send_message(msg)
    except Exception as e:
        print("Email not sent:", e)

def save_user():
    name = input("Username: ").strip().lower()
    password = getpass.getpass("Password (8+ characters): ")
    if not name or len(password) < 8:
        sys.exit("Username khali hai ya password 8 characters se chhota hai.")
    email = input("Email (for password reset): ").strip().lower()
    salt = secrets.token_hex(16)
    query("INSERT OR REPLACE INTO users (username, salt, hash, email) VALUES (?,?,?,?)",
          (name, salt, make_hash(password, salt), email))
    print("Saved:", name)

def setup():
    query("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, salt TEXT, hash TEXT)")
    if "email" not in [c["name"] for c in query("PRAGMA table_info(users)")]:
        query("ALTER TABLE users ADD COLUMN email TEXT")
    for table, cols in TABLES.items():
        query(f"CREATE TABLE IF NOT EXISTS {table} (id INTEGER PRIMARY KEY, {', '.join(c + ' TEXT' for c in cols)})")

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GPGC Miran Shah CMS</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:'Plus Jakarta Sans',Segoe UI,sans-serif;background:#f8fafc;color:#0f172a}
[hidden]{display:none!important}
#login{display:flex;flex-wrap:wrap;min-height:100vh}
.hero{flex:1 1 320px;padding:48px 36px;color:#fff;background:linear-gradient(150deg,#0f766e,#0d9488,#4338ca)}
.hero h1{font-size:2.6rem;margin:0 0 16px;max-width:11em}
.side{flex:1 1 320px;display:grid;place-items:center;padding:24px}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:24px;width:100%;max-width:340px}
input,select{display:block;width:100%;padding:10px;margin:4px 0 14px;border:1px solid #cbd5e1;border-radius:8px;font:inherit}
button{border:0;border-radius:8px;padding:10px 16px;font:inherit;cursor:pointer;color:#fff;background:linear-gradient(90deg,#0d9488,#4f46e5)}
header{display:flex;justify-content:space-between;align-items:center;padding:12px 20px;background:#0f766e;color:#fff}
nav{display:flex;flex-wrap:wrap;gap:8px;padding:16px 20px}nav button[aria-current]{outline:3px solid #0f172a}
main{padding:0 20px 40px}.wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;background:#fff}th,td{border:1px solid #e2e8f0;padding:8px;text-align:left}
#add{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px;align-items:start}#add input{width:180px;margin:0}
#msg,#note{color:#b91c1c}
</style>
<div id="login">
 <section class="hero"><h1>Government Post Graduate College Miran Shah</h1><p>Attendance, fees and student records in one place.</p></section>
 <section class="side"><form class="card" id="signin">
  <h2>Welcome back</h2>
  <label>Username<input name="username" autocomplete="username" required></label>
  <label>Password<input name="password" type="password" autocomplete="current-password" required></label>
  <button>Sign in to Portal</button><p id="msg" role="alert"></p>
  <a href="#" id="toForgot">Forgot password?</a>
 </form>
 <form class="card" id="forgot" hidden>
  <h2>Reset password</h2>
  <label>Email<input name="email" type="email" required></label>
  <button type="button" id="sendCode">Email me a code</button>
  <label><br>Code<input name="code" inputmode="numeric" required></label>
  <label>New password<input name="password" type="password" minlength="8" autocomplete="new-password" required></label>
  <button>Change password</button><p id="fmsg" role="status"></p>
  <a href="#" id="back">Back to sign in</a>
 </form></section>
</div>
<div id="app" hidden>
 <header><strong id="who"></strong><button id="logout">Logout</button></header>
 <nav id="nav"></nav>
 <main><h2 id="title"></h2><p id="note" role="alert"></p><form id="add"></form><div class="wrap"><table id="list"></table></div></main>
</div>
<script>
const $ = id => document.getElementById(id);
let tables = {}, current = "students";
async function api(path, data) {
  const res = await fetch(path, data ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)} : {});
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
  } catch (e) { showLogin(); }
}
async function show(name) {
  current = name; $("note").textContent = "";
  const all = {};
  for (const t in tables) all[t] = await api("/api/" + t);
  $("nav").replaceChildren(...Object.keys(tables).map(t => {
    const b = el("button", t + " (" + all[t].length + ")");
    if (t === name) b.setAttribute("aria-current", "page");
    b.onclick = () => show(t); return b;
  }));
  $("title").textContent = name;
  $("add").replaceChildren(...tables[name].map(c => {
    const i = document.createElement("input");
    i.name = c; i.required = true; i.placeholder = c.replace("_", " ");
    if (c.includes("date")) { i.type = "date"; i.title = i.placeholder; }
    return i;
  }), el("button", "Add"));
  const head = document.createElement("tr");
  head.append(...tables[name].map(c => el("th", c.replace("_", " "))), el("th", ""));
  $("list").replaceChildren(head, ...all[name].map(row => {
    const tr = document.createElement("tr"), td = document.createElement("td"), del = el("button", "Delete");
    let sure = false;
    del.onclick = async () => {
      if (!sure) { sure = true; del.textContent = "Confirm delete"; return; }
      await api("/api/delete", {table:name, id:row.id}); show(name);
    };
    td.append(del);
    tr.append(...tables[name].map(c => el("td", row[c])), td);
    return tr;
  }));
}
$("signin").onsubmit = async e => {
  e.preventDefault(); $("msg").textContent = "";
  try { await api("/api/login", Object.fromEntries(new FormData(e.target))); e.target.reset(); start(); }
  catch (err) { $("msg").textContent = err.message; }
};
$("add").onsubmit = async e => {
  e.preventDefault();
  try { await api("/api/" + current, Object.fromEntries(new FormData(e.target))); show(current); }
  catch (err) { $("note").textContent = err.message; }
};
function swap(forgot) { $("signin").hidden = forgot; $("forgot").hidden = !forgot; }
$("toForgot").onclick = e => { e.preventDefault(); swap(true); };
$("back").onclick = e => { e.preventDefault(); swap(false); };
$("sendCode").onclick = async () => {
  const box = $("forgot").elements.email;
  if (!box.reportValidity()) return;
  try { $("fmsg").textContent = (await api("/api/forgot", {email:box.value})).message; }
  catch (err) { $("fmsg").textContent = err.message; }
};
$("forgot").onsubmit = async e => {
  e.preventDefault();
  try {
    await api("/api/reset", Object.fromEntries(new FormData(e.target)));
    e.target.reset(); $("fmsg").textContent = ""; swap(false);
    $("msg").textContent = "Password changed. Sign in with the new one.";
  } catch (err) { $("fmsg").textContent = err.message; }
};
$("logout").onclick = async () => { await api("/api/logout", {}); showLogin(); };
start();
</script></html>"""

class Handler(BaseHTTPRequestHandler):
    def send(self, body, code=200, cookie=None, kind="application/json"):
        data = (body if kind == "text/html" else json.dumps(body)).encode()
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
        if self.path == "/":
            return self.send(PAGE, kind="text/html")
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
        if self.path == "/api/forgot":
            return self.forgot(data)
        if self.path == "/api/reset":
            return self.reset(data)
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

    def forgot(self, data):
        if not MAIL.exists():
            return self.send({"error": "Email is not set up yet (mail.json is missing)."}, 503)
        email = str(data.get("email", "")).strip().lower()
        recent = email in CODES and time.time() - CODES[email][3] < 60
        if email and not recent and query("SELECT 1 FROM users WHERE email=?", (email,)):
            code = f"{secrets.randbelow(10**6):06d}"
            CODES[email] = [code, time.time() + 600, 0, time.time()]
            threading.Thread(target=send_code, args=(email, code), daemon=True).start()
        self.send({"message": "If this email is registered, a code has been sent."})

    def reset(self, data):
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if len(password) < 8:
            return self.send({"error": "Use at least 8 characters."}, 400)
        entry = CODES.get(email)
        if not entry or entry[1] < time.time() or entry[2] >= 5:
            return self.send({"error": "Code is wrong or expired. Request a new one."}, 400)
        if not hmac.compare_digest(entry[0].encode(), str(data.get("code", "")).strip().encode()):
            entry[2] += 1
            return self.send({"error": "Code is wrong or expired. Request a new one."}, 400)
        del CODES[email]
        for row in query("SELECT username FROM users WHERE email=?", (email,)):
            salt = secrets.token_hex(16)
            query("UPDATE users SET salt=?, hash=? WHERE username=?", (salt, make_hash(password, salt), row["username"]))
            FAILS.pop(row["username"], None)
            for sid in [k for k, v in SESSIONS.items() if v[0] == row["username"]]:
                SESSIONS.pop(sid, None)
        self.send({})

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
        print("Open http://localhost:8000")
        ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
