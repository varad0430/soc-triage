"""Case queue, analyst actions and history. Agent verdicts are never overwritten by analysts."""
import json
from datetime import datetime

VERDICTS = ("true_positive", "false_positive", "needs_review")

def ensure(db):
    db.execute("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, case_id INT REFERENCES cases(id),"
               " ts TEXT, who TEXT, action TEXT, detail TEXT)")
    # Every alert gets a case, whether or not the model ever runs.
    db.execute("INSERT OR IGNORE INTO cases(alert_id,status,evidence) "
               "SELECT id,'untriaged',json_array(event_id) FROM alerts")
    db.commit()

def state(db, case_id):
    verdict, closed = None, False
    for h in db.execute("SELECT * FROM history WHERE case_id=? ORDER BY id", (case_id,)):
        if h["action"] == "verdict":
            verdict = h["detail"].split(":")[0]
        elif h["action"] in ("close", "reopen"):
            closed = h["action"] == "close"
    return verdict, closed

def queue(db):
    ensure(db)
    rows = db.execute("SELECT c.id, c.status, c.verdict, c.summary, a.rule, a.host, a.user, a.ip, e.ts "
                      "FROM cases c JOIN alerts a ON a.id=c.alert_id JOIN events e ON e.id=a.event_id ORDER BY e.ts DESC")
    out = []
    for r in map(dict, rows.fetchall()):
        analyst, closed = state(db, r["id"])
        r.update(analyst=analyst, closed=closed, final=analyst or r["verdict"] or r["status"])
        out.append(r)
    return out

def act(db, case_id, who, action, value, note):
    who, note = who.strip()[:60], note.strip()[:500]
    if not who:
        raise ValueError("Enter your name.")
    verdict, closed = state(db, case_id)
    if closed and action != "reopen":
        raise ValueError("This case is closed. Reopen it first.")
    if action == "verdict" and value in VERDICTS:
        detail = f"{value}: {note}"
    elif action == "comment" and note:
        detail = note
    elif action == "close" and note and verdict:
        detail = note
    elif action == "reopen" and closed:
        detail = note
    else:
        raise ValueError("To close, set a verdict and give a reason. Comments cannot be empty.")
    db.execute("INSERT INTO history(case_id,ts,who,action,detail) VALUES(?,?,?,?,?)",
               (case_id, datetime.now().isoformat(timespec="seconds"), who, action, detail))
    db.commit()

def timeline(db, case_id):
    return db.execute(
        "SELECT e.* FROM cases c JOIN alerts a ON a.id=c.alert_id JOIN events x ON x.id=a.event_id "
        "JOIN events e ON e.host=x.host AND datetime(e.ts) BETWEEN datetime(x.ts,'-30 minutes') "
        "AND datetime(x.ts,'+30 minutes') WHERE c.id=? ORDER BY e.ts LIMIT 200", (case_id,)).fetchall()
