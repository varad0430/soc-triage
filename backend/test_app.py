import json
import agent, store

def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("SOC_DB", str(tmp_path / "t.db"))
    store.generate(str(tmp_path / "e.jsonl"))
    db = store.connect()
    assert store.ingest(db, str(tmp_path / "e.jsonl")) == (20000, 0)
    store.detect(db)
    return db

def test_each_planted_incident_alerts_once(tmp_path, monkeypatch):
    db = setup(tmp_path, monkeypatch)
    assert sorted(r["rule"] for r in db.execute("SELECT rule FROM alerts")) == [
        "Brute force then success", "New admin user", "Suspicious PowerShell"]

def test_model_failure_keeps_untriaged_case(tmp_path, monkeypatch):
    db = setup(tmp_path, monkeypatch)
    def fail(_): raise TimeoutError("no model")
    monkeypatch.setattr(agent, "call_model", fail)
    case = agent.triage(db, 1)
    assert db.execute("SELECT status FROM cases WHERE id=?", (case,)).fetchone()[0] == "untriaged"

def test_tool_call_then_cited_verdict(tmp_path, monkeypatch):
    db = setup(tmp_path, monkeypatch)
    eid = db.execute("SELECT event_id FROM alerts WHERE id=1").fetchone()[0]
    replies = [{"tool_calls": [{"id": "1", "function": {"name": "search_by_ip", "arguments": '{"ip":"203.0.113.45"}'}}]},
               {"content": json.dumps({"verdict": "true_positive", "summary": "ok", "evidence_ids": [eid]})}]
    monkeypatch.setattr(agent, "call_model", lambda _: replies.pop(0))
    case = agent.triage(db, 1)
    assert db.execute("SELECT verdict FROM cases WHERE id=?", (case,)).fetchone()[0] == "true_positive"
