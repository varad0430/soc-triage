from fastapi.testclient import TestClient
import agent, main
from test_app import setup

def test_demo_asks_for_key_then_uses_it(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    monkeypatch.setattr(main, "DEMO", True)
    used = []
    def fake(_):
        used.append(agent.CONFIG.get())
        raise TimeoutError("no network in tests")
    monkeypatch.setattr(agent, "call_model", fake)
    web = TestClient(main.app)
    assert "AI key set-up" in web.post("/triage/1").text
    web.post("/setup", data={"provider": "nim", "key": "test-key"})
    page = web.post("/triage/1").text
    assert used[0][:2] == ("https://integrate.api.nvidia.com/v1", "test-key")
    assert "untriaged" in page and "test-key" not in page
