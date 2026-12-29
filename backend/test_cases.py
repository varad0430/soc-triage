from fastapi.testclient import TestClient
import main
from test_app import setup

def test_analyst_flow_and_history(tmp_path, monkeypatch):
    db = setup(tmp_path, monkeypatch)
    web = TestClient(main.app)
    assert web.get("/").text.count("href='/case/") == 3
    def post(**data):
        return web.post("/case/1", data=data)
    assert "set a verdict" in post(who="Asha", action="close", note="done").text
    post(who="Asha", action="verdict", value="false_positive", note="known test")
    post(who="Asha", action="close", note="expected activity")
    assert "Reopen it first" in post(who="Ravi", action="comment", note="late").text
    rows = db.execute("SELECT who, action FROM history ORDER BY id").fetchall()
    assert [tuple(r) for r in rows] == [("Asha", "verdict"), ("Asha", "close")]
    assert web.get("/report").status_code == 200
    assert "Timeline" in web.get("/case/1").text
