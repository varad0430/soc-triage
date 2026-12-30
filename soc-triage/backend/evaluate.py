"""Measure the real model on 3 planted incidents and 2 harmless look-alikes."""
import os, tempfile, time
os.environ["SOC_DB"] = os.path.join(tempfile.mkdtemp(), "eval.db")
import agent, store

db = store.connect()
store.generate(os.path.join(tempfile.gettempdir(), "eval.jsonl"))
store.ingest(db, os.path.join(tempfile.gettempdir(), "eval.jsonl"))
db.execute("INSERT OR IGNORE INTO sources(name) VALUES('linux')")
def add(ts, host, user, ip, action, detail=""):
    db.execute("INSERT INTO events(source_id,ts,host,user,ip,action,detail) VALUES(1,?,?,?,?,?,?)", (ts, host, user, ip, action, detail))
for i in range(5):
    add(f"2026-12-24T09:00:0{i}", "db01", "ravi", "192.168.1.15", "login_failed")
add("2026-12-24T09:00:30", "db01", "ravi", "192.168.1.15", "login_success")
add("2026-12-24T11:00:00", "acct-pc", "svc-backup", "192.168.1.2", "admin_added", "approved change CHG-104, backup service setup")
store.detect(db)
print("| Alert | Host | User | Expected | Got | Seconds |\n|---|---|---|---|---|---|")
right = total = 0
for a in db.execute("SELECT * FROM alerts ORDER BY id").fetchall():
    expected = "false_positive" if a["user"] in ("ravi", "svc-backup") else "true_positive"
    start = time.time()
    case = agent.triage(db, a["id"])
    got = db.execute("SELECT verdict FROM cases WHERE id=?", (case,)).fetchone()[0] or "untriaged"
    total += 1
    right += got == expected
    print(f"| {a['rule']} | {a['host']} | {a['user']} | {expected} | {got} | {time.time() - start:.0f} |", flush=True)
print(f"\nCorrect: {right} of {total}")
