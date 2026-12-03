import os, sqlite3, threading, secrets, string
from functools import wraps
from flask import Flask, request, redirect, url_for, session, render_template_string, abort
import telebot

DB=os.getenv("DB_PATH","master_refer.db")
BOT_TOKEN=os.environ["BOT_TOKEN"]
ADMIN_ID=int(os.getenv("ADMIN_ID","8325075830"))
ADMIN_PASSWORD=os.environ["ADMIN_PASSWORD"]
BASE_URL=os.getenv("BASE_URL","http://localhost:5000")
bot=telebot.TeleBot(BOT_TOKEN)
app=Flask(__name__)
app.secret_key=os.environ["FLASK_SECRET"]

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, telegram_id TEXT UNIQUE,
          name TEXT, code TEXT UNIQUE, referred_by TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS apps(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, referral_url TEXT,
          active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS referrals(
          id INTEGER PRIMARY KEY AUTOINCREMENT, app_id INTEGER, referrer_code TEXT,
          invitee TEXT, status TEXT DEFAULT 'pending',
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(app_id, invitee)
        );
        """)
        for name in ("Yono Master","AdPe"):
            c.execute("INSERT OR IGNORE INTO apps(name,referral_url) VALUES(?,?)",(name,""))

def make_code():
    alphabet=string.ascii_uppercase+string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(8))

def get_or_create(tid,name,start_code=None):
    with db() as c:
        row=c.execute("SELECT * FROM users WHERE telegram_id=?",(str(tid),)).fetchone()
        if row: return row
        code=make_code()
        ref=None
        if start_code:
            r=c.execute("SELECT code FROM users WHERE code=?",(start_code,)).fetchone()
            if r and r["code"] != code: ref=r["code"]
        c.execute("INSERT INTO users(telegram_id,name,code,referred_by) VALUES(?,?,?,?)",
                  (str(tid),name,code,ref))
        return c.execute("SELECT * FROM users WHERE telegram_id=?",(str(tid),)).fetchone()

@bot.message_handler(commands=["start"])
def start(m):
    payload=m.text.split(maxsplit=1)[1].strip() if len(m.text.split())>1 else None
    u=get_or_create(m.from_user.id,m.from_user.first_name,payload)
    link=f"{BASE_URL}/r/{u['code']}"
    bot.reply_to(m, f"Welcome, {u['name']}!\\nYour referral code: {u['code']}\\nYour website invite link: {link}\\nUse /apps to view partner apps.")

@bot.message_handler(commands=["apps"])
def apps_cmd(m):
    with db() as c: rows=c.execute("SELECT name,referral_url FROM apps WHERE active=1").fetchall()
    if not rows: return bot.reply_to(m,"No apps are active yet.")
    msg="Available apps:\\n"
    for r in rows:
        msg += f"\\n{r['name']}: {r['referral_url'] or 'Referral link not configured yet'}"
    bot.reply_to(m,msg)

def admin_only(f):
    @wraps(f)
    def wrapped(*a,**kw):
        if not session.get("admin"): return redirect(url_for("login"))
        return f(*a,**kw)
    return wrapped

@app.get("/")
def home():
    return render_template_string("""
    <h2>Master Refer</h2><p>Real referral tracking for partner programs.</p>
    <p><a href='/apps'>View available apps</a> · <a href='/login'>Admin</a></p>
    """)

@app.get("/r/<code>")
def referral(code):
    with db() as c:
        u=c.execute("SELECT code FROM users WHERE code=?",(code,)).fetchone()
        if not u: abort(404)
        session["ref_code"]=code
        apps=c.execute("SELECT * FROM apps WHERE active=1").fetchall()
    return render_template_string("""
    <h2>You've been invited to Master Refer</h2>
    <p>Referral code: <b>{{code}}</b></p>
    <p>Select a partner app below. A visit is not counted as a completed referral;
    completion must be confirmed by the partner's official API/postback or admin review.</p>
    {% for a in apps %}
      <p><b>{{a['name']}}</b> — <a href='/out/{{a["id"]}}'>Open partner link</a></p>
    {% endfor %}
    """,code=code,apps=apps)

@app.get("/out/<int:app_id>")
def out(app_id):
    with db() as c: a=c.execute("SELECT * FROM apps WHERE id=? AND active=1",(app_id,)).fetchone()
    if not a: abort(404)
    if not a["referral_url"]: return "Partner link not configured yet.",400
    return redirect(a["referral_url"])

@app.get("/apps")
def public_apps():
    with db() as c: rows=c.execute("SELECT name FROM apps WHERE active=1").fetchall()
    return render_template_string("<h2>Partner apps</h2><ul>{% for a in rows %}<li>{{a['name']}}</li>{% endfor %}</ul>",rows=rows)

@app.route("/login",methods=["GET","POST"])
def login():
    error=""
    if request.method=="POST":
        if request.form.get("password")==ADMIN_PASSWORD:
            session["admin"]=True; return redirect("/admin")
        error="Incorrect password"
    return render_template_string("""<h2>Admin login</h2><form method=post>
    <input type=password name=password placeholder='Admin password' required>
    <button>Login</button></form><p>{{error}}</p>""",error=error)

@app.get("/logout")
def logout():
    session.clear(); return redirect("/")

@app.route("/admin",methods=["GET","POST"])
@admin_only
def admin():
    notice=""
    if request.method=="POST":
        action=request.form.get("action")
        with db() as c:
            if action=="app":
                c.execute("UPDATE apps SET referral_url=? WHERE id=?",
                          (request.form.get("url","").strip(),request.form.get("app_id")))
            elif action=="status":
                c.execute("UPDATE referrals SET status=? WHERE id=?",
                          (request.form.get("status"),request.form.get("ref_id")))
        notice="Saved."
    with db() as c:
        users=c.execute("SELECT * FROM users ORDER BY id DESC LIMIT 100").fetchall()
        apps=c.execute("SELECT * FROM apps").fetchall()
        refs=c.execute("""SELECT r.*,a.name app_name FROM referrals r
                          LEFT JOIN apps a ON a.id=r.app_id ORDER BY r.id DESC LIMIT 100""").fetchall()
        counts=c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        pending=c.execute("SELECT COUNT(*) n FROM referrals WHERE status='pending'").fetchone()["n"]
        verified=c.execute("SELECT COUNT(*) n FROM referrals WHERE status='verified'").fetchone()["n"]
    return render_template_string("""
    <h2>Master Refer Admin</h2><p>{{notice}}</p>
    <p>Users: {{counts}} | Pending: {{pending}} | Verified: {{verified}}</p>
    <h3>Partner links</h3>
    {% for a in apps %}<form method=post>
      <input type=hidden name=action value=app><input type=hidden name=app_id value={{a['id']}}>
      <b>{{a['name']}}</b> <input name=url size=55 value="{{a['referral_url']}}" placeholder="Official partner referral URL">
      <button>Save</button></form>{% endfor %}
    <h3>Recent users</h3><table border=1 cellpadding=5><tr><th>Name</th><th>Telegram ID</th><th>Code</th><th>Referred by</th></tr>
    {% for u in users %}<tr><td>{{u['name']}}</td><td>{{u['telegram_id']}}</td><td>{{u['code']}}</td><td>{{u['referred_by'] or '-'}}</td></tr>{% endfor %}</table>
    <h3>Referral conversions</h3><p>Only add conversions after real partner confirmation. This starter has no fake auto-verification.</p>
    <table border=1 cellpadding=5><tr><th>App</th><th>Invitee</th><th>Referrer</th><th>Status</th><th>Update</th></tr>
    {% for r in refs %}<tr><td>{{r['app_name']}}</td><td>{{r['invitee']}}</td><td>{{r['referrer_code']}}</td><td>{{r['status']}}</td>
    <td><form method=post><input type=hidden name=action value=status><input type=hidden name=ref_id value={{r['id']}}>
    <select name=status><option>pending</option><option value=verified>verified</option><option value=rejected>rejected</option></select><button>Save</button></form></td></tr>{% endfor %}</table>
    <p><a href=/logout>Logout</a></p>
    """,notice=notice,counts=counts,pending=pending,verified=verified,users=users,apps=apps,refs=refs)

if __name__=="__main__":
    init()
    threading.Thread(target=lambda: bot.infinity_polling(skip_pending=True),daemon=True).start()
    app.run(host="0.0.0.0",port=int(os.getenv("PORT","5000")))
