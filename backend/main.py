"""Web console: alert queue, case page and daily report."""
import json, sys
from html import escape
from urllib.parse import parse_qs
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
import agent, cases, store

app = FastAPI()
CSS = ("body{font:15px system-ui;max-width:960px;margin:auto;padding:16px}table{width:100%;border-collapse:collapse}"
       "td,th{border-bottom:1px solid #ccc;padding:6px;text-align:left}pre{white-space:pre-wrap}"
       ".hit{background:#ffe8a3;color:#000}input,select,button{font:inherit;padding:5px;margin:2px}.err{color:#b00020}")

def e(value):
    return escape(str(value if value is not None else ""))

def label(value):
    return e(value).replace("_", " ")

def table(head, rows):
    cells = "".join(f"<th>{h}</th>" for h in head)
    return f"<div style='overflow-x:auto'><table><tr>{cells}</tr>{rows}</table></div>"

def page(body):
    return HTMLResponse("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<title>SOC Triage</title><style>{CSS}</style><p><a href='/'>Queue</a> | <a href='/report'>Daily report</a></p>" + body)

@app.get("/")
def home(show: str = "open"):
    items = cases.queue(store.connect())
    shown = [c for c in items if show == "all" or c["closed"] == (show == "closed")]
    rows = "".join(f"<tr><td><a href='/case/{c['id']}'>{e(c['rule'])}</a><td>{e(c['host'])}<td>{e(c['user'])}"
                   f"<td>{e(c['ts'])}<td>{label(c['final'])}<td>{'closed' if c['closed'] else 'open'}" for c in shown)
    empty = "" if shown else "<p>No cases here. If nothing is loaded, run <code>python main.py load</code>.</p>"
    return page("<h1>Alert queue</h1><p><a href='/?show=open'>Open</a> | <a href='/?show=closed'>Closed</a> | "
                "<a href='/?show=all'>All</a></p>" + table(["Alert", "Host", "User", "Time", "Verdict", "State"], rows) + empty)

@app.get("/case/{case_id}")
def case(case_id: int, error: str = ""):
    db = store.connect()
    c = next((c for c in cases.queue(db) if c["id"] == case_id), None)
    if c is None:
        raise HTTPException(404, "Case not found")
    evidence = set(json.loads(db.execute("SELECT evidence FROM cases WHERE id=?", (case_id,)).fetchone()[0]))
    lines = "".join(f"<tr class='{'hit' if t['id'] in evidence else ''}'><td>{t['id']}<td>{e(t['ts'])}<td>{e(t['user'])}"
                    f"<td>{e(t['ip'])}<td>{e(t['action'])}<td>{e(t['detail'])}" for t in cases.timeline(db, case_id))
    history = "".join(f"<tr><td>{e(h['ts'])}<td>{e(h['who'])}<td>{e(h['action'])}<td>{label(h['detail'])}"
                      for h in db.execute("SELECT * FROM history WHERE case_id=? ORDER BY id", (case_id,)))
    runs = "".join(f"<details><summary>{e(r['outcome'])} ({r['seconds']} s)</summary><pre>"
                   f"{e(json.dumps(json.loads(r['trace']), indent=1))}</pre></details>"
                   for r in db.execute("SELECT * FROM agent_runs WHERE case_id=? ORDER BY id DESC", (case_id,)))
    options = "".join(f"<option value={v}>{label(v)}</option>" for v in cases.VERDICTS)
    return page(f"<h1>Case {case_id}: {e(c['rule'])}</h1><p>{e(c['host'])}, {e(c['user'])}, {e(c['ip'])}</p>"
        f"<p><b>Agent:</b> {label(c['verdict'] or c['status'])}. {e(c['summary'] or 'No model conclusion. Review by hand.')}<br>"
        f"<b>Analyst:</b> {label(c['analyst'] or 'no verdict yet')} ({'closed' if c['closed'] else 'open'})</p>"
        f"<form method=post action='/triage/{case_id}'><button>Run agent</button></form>"
        f"<p class=err>{e(error)}</p><form method=post action='/case/{case_id}'><input name=who placeholder='Your name' required>"
        "<select name=action><option value=verdict>Set verdict</option><option value=comment>Add comment</option>"
        "<option value=close>Close case</option><option value=reopen>Reopen case</option></select>"
        f"<select name=value>{options}</select><input name=note placeholder='Comment or reason' size=40><button>Save</button></form>"
        "<h2>Timeline (30 minutes either side)</h2><p>Highlighted lines are evidence.</p>"
        + table(["Line", "Time", "User", "IP", "Action", "Detail"], lines)
        + "<h2>Case history</h2>" + table(["When", "Who", "What", "Detail"], history) + "<h2>Agent runs</h2>" + (runs or "<p>No runs yet.</p>"))

@app.post("/case/{case_id}")
async def update(case_id: int, request: Request):
    form = {k: v[0] for k, v in parse_qs((await request.body()).decode()).items()}
    db = store.connect()
    cases.ensure(db)
    if not db.execute("SELECT 1 FROM cases WHERE id=?", (case_id,)).fetchone():
        raise HTTPException(404, "Case not found")
    try:
        cases.act(db, case_id, form.get("who", ""), form.get("action", ""), form.get("value", ""), form.get("note", ""))
    except ValueError as err:
        return case(case_id, str(err))
    return RedirectResponse(f"/case/{case_id}", status_code=303)

@app.post("/triage/{case_id}")
def run(case_id: int):
    db = store.connect()
    row = db.execute("SELECT alert_id FROM cases WHERE id=?", (case_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Case not found")
    if cases.state(db, case_id)[1]:
        return case(case_id, "This case is closed. Reopen it first.")
    agent.triage(db, row[0])
    return RedirectResponse(f"/case/{case_id}", status_code=303)

@app.get("/report")
def report(day: str = ""):
    items = cases.queue(store.connect())
    day = day or (items[0]["ts"][:10] if items else "")
    today = [c for c in items if c["ts"].startswith(day)] if day else []
    body = "".join(f"<h3>{e(c['rule'])} on {e(c['host'])}</h3><p>Time: {e(c['ts'])}. Account: {e(c['user'])}.<br>"
                   f"Verdict: {label(c['final'])} ({'analyst' if c['analyst'] else 'not yet confirmed by an analyst'}). "
                   f"State: {'closed' if c['closed'] else 'open'}.</p>" for c in today)
    return page(f"<h1>Daily security report: {e(day)}</h1><form><input type=date name=day value='{e(day)}'><button>Show</button></form>"
                f"<p>{len(today)} case(s), {sum(not c['closed'] for c in today)} still open.</p>" + (body or "<p>No alerts on this day.</p>"))

if __name__ == "__main__" and sys.argv[1:2] == ["load"]:
    db = store.connect()
    if db.execute("SELECT 1 FROM events LIMIT 1").fetchone() and len(sys.argv) < 3:
        sys.exit("Data is already loaded. Delete soc.db to start again.")
    path = sys.argv[2] if len(sys.argv) > 2 else "events.jsonl"
    if len(sys.argv) < 3:
        store.generate(path)
    print("loaded %d, rejected %d" % store.ingest(db, path))
    store.detect(db)
