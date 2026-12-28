"""Data model, synthetic data, ingestion and detection rules."""
import json, os, random, sqlite3
from datetime import datetime, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, name TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, source_id INT REFERENCES sources(id),
  ts TEXT, host TEXT, user TEXT, ip TEXT, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, rule TEXT, host TEXT, user TEXT, ip TEXT,
  event_id INT, UNIQUE(rule, event_id));
CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, alert_id INT UNIQUE REFERENCES alerts(id),
  status TEXT, verdict TEXT, summary TEXT, evidence TEXT);
CREATE TABLE IF NOT EXISTS agent_runs(id INTEGER PRIMARY KEY, case_id INT REFERENCES cases(id),
  started TEXT, seconds REAL, outcome TEXT, trace TEXT);
"""
FIELDS = ("ts", "host", "user", "ip", "action", "detail")

def connect():
    db = sqlite3.connect(os.getenv("SOC_DB", "soc.db"))
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

def generate(path="events.jsonl", count=20000, seed=7):
    rnd, start = random.Random(seed), datetime(2026, 12, 20)
    def ev(sec, source, host, user, ip, action, detail=""):
        return dict(source=source, ts=(start + timedelta(seconds=sec)).isoformat(), host=host,
                    user=user, ip=ip, action=action, detail=detail)
    planted = [ev(90000 + i * 5, "linux", "web01", "admin", "203.0.113.45", "login_failed") for i in range(12)]
    planted += [ev(90070, "linux", "web01", "admin", "203.0.113.45", "login_success"),
                ev(180000, "windows", "acct-pc", "helpdesk2", "192.168.1.20", "admin_added", "added to Administrators"),
                ev(260000, "windows", "hr-pc", "priya", "192.168.1.31", "process", "powershell.exe -nop -w hidden -enc SQBFAFgA")]
    normal = []
    for _ in range(count - len(planted)):
        source = rnd.choice(["linux", "windows"])
        host = rnd.choice(["web01", "db01"] if source == "linux" else ["acct-pc", "hr-pc"])
        action = rnd.choices(["login_success", "login_failed", "process"], [70, 3, 27])[0]
        detail = rnd.choice(["backup.sh", "excel.exe", "powershell.exe Get-Date"]) if action == "process" else ""
        normal.append(ev(rnd.randrange(432000), source, host, rnd.choice(["ravi", "priya", "asha"]),
                         f"192.168.1.{rnd.randrange(10, 60)}", action, detail))
    with open(path, "w") as f:
        for e in sorted(normal + planted, key=lambda e: e["ts"]):
            f.write(json.dumps(e) + "\n")

def ingest(db, path):
    good = bad = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                e = json.loads(line)
                values = [str(e[k])[:500] for k in FIELDS]
                datetime.fromisoformat(values[0])
                db.execute("INSERT OR IGNORE INTO sources(name) VALUES(?)", (str(e["source"]),))
                sid = db.execute("SELECT id FROM sources WHERE name=?", (str(e["source"]),)).fetchone()[0]
                db.execute("INSERT INTO events(source_id,ts,host,user,ip,action,detail) VALUES(?,?,?,?,?,?,?)", [sid] + values)
                good += 1
            except (ValueError, KeyError, TypeError):
                bad += 1
    db.commit()
    return good, bad

def detect(db):
    rules = {
        "Brute force then success": """SELECT * FROM events s WHERE action='login_success' AND
          (SELECT COUNT(*) FROM events f WHERE f.action='login_failed' AND f.ip=s.ip AND f.host=s.host AND f.user=s.user
           AND datetime(f.ts) BETWEEN datetime(s.ts,'-10 minutes') AND datetime(s.ts)) >= 5""",
        "New admin user": "SELECT * FROM events WHERE action='admin_added'",
        "Suspicious PowerShell": "SELECT * FROM events WHERE action='process' AND detail LIKE '%powershell% -enc %'"}
    db.execute("CREATE INDEX IF NOT EXISTS ix ON events(ip, host, action)")
    for rule, sql in rules.items():
        for e in db.execute(sql).fetchall():
            db.execute("INSERT OR IGNORE INTO alerts(rule,host,user,ip,event_id) VALUES(?,?,?,?,?)",
                       (rule, e["host"], e["user"], e["ip"], e["id"]))
    db.commit()
