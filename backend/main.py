"""Web list of alerts and case pages."""
import json, sys
from html import escape
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
import agent, store

app = FastAPI()

def page(body):
    return HTMLResponse("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        "<title>SOC Triage</title><style>body{font:15px system-ui;max-width:900px;margin:auto;padding:16px}"
        "td,th{border-bottom:1px solid #ccc;padding:6px;text-align:left}pre{white-space:pre-wrap}</style>"
        "<h1><a href='/'>SOC Triage</a></h1>" + body)

@app.get("/")
def alerts():
    rows = store.connect().execute("SELECT a.*, c.status, c.verdict FROM alerts a LEFT JOIN cases c ON c.alert_id=a.id").fetchall()
    if not rows:
        return page("<p>No alerts yet. Run <code>python main.py load</code>.</p>")
    body = "".join(f"<tr><td>{escape(r['rule'])}<td>{escape(r['host'])}<td>{escape(r['user'])}"
                   f"<td>{escape(r['verdict'] or r['status'] or 'new')}<td><form method=post action='/triage/{r['id']}'>"
                   "<button>Triage</button></form>" for r in rows)
    return page("<table><tr><th>Alert<th>Host<th>User<th>Result<th></tr>" + body + "</table>")

@app.post("/triage/{alert_id}")
def run(alert_id: int):
    case_id = agent.triage(store.connect(), alert_id)
    if case_id is None:
        raise HTTPException(404, "Alert not found")
    return RedirectResponse(f"/case/{case_id}", status_code=303)

@app.get("/case/{case_id}")
def case(case_id: int):
    db = store.connect()
    c = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
    if c is None:
        raise HTTPException(404, "Case not found")
    ids = json.loads(c["evidence"])
    lines = db.execute(f"SELECT * FROM events WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()
    body = f"<h2>Case {case_id}: {escape(c['verdict'] or c['status'])}</h2><p>{escape(c['summary'] or 'No model conclusion. Review by hand.')}</p>"
    body += "<h3>Evidence</h3><pre>" + escape("\n".join(json.dumps(dict(e)) for e in lines)) + "</pre><h3>Agent runs</h3>"
    for r in db.execute("SELECT * FROM agent_runs WHERE case_id=? ORDER BY id DESC", (case_id,)):
        body += f"<details><summary>{escape(r['outcome'])} ({r['seconds']} s)</summary><pre>{escape(json.dumps(json.loads(r['trace']), indent=1))}</pre></details>"
    return page(body)

if __name__ == "__main__" and sys.argv[1:2] == ["load"]:
    db = store.connect()
    if db.execute("SELECT 1 FROM events LIMIT 1").fetchone() and len(sys.argv) < 3:
        sys.exit("Data is already loaded. Delete soc.db to start again.")
    path = sys.argv[2] if len(sys.argv) > 2 else "events.jsonl"
    if len(sys.argv) < 3:
        store.generate(path)
    print("loaded %d, rejected %d" % store.ingest(db, path))
    store.detect(db)
