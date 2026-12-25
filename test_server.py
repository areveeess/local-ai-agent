import pytest
from fastapi.testclient import TestClient
import server


class FakeSandbox:
    """Stands in for the Docker sandbox, so these tests don't need Docker."""
    def __init__(self, session_id, owner):
        self.workspace = None

    def start(self):
        pass

    def discard(self):
        pass


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "API_KEY", "test-key")
    monkeypatch.setattr(server, "MODELS", ["model-a", "model-b"])
    monkeypatch.setattr(server, "Sandbox", FakeSandbox)
    monkeypatch.setattr(server, "SESSIONS", {})
    return TestClient(server.app, headers={"X-API-Key": "test-key"})


def test_models_need_a_key(client):
    assert client.get("/models", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/models").json() == {"models": ["model-a", "model-b"], "default": "model-a"}


def test_session_uses_the_default_model(client):
    assert client.post("/sessions").json()["model"] == "model-a"


def test_unknown_model_is_refused(client):
    assert client.post("/sessions", json={"model": "expensive-model"}).status_code == 400
    assert server.SESSIONS == {}


def test_messages_use_the_sessions_model(client, monkeypatch):
    used = []

    def fake_turn(messages, text, tools, approve, on_tool, model=None):
        used.append(model)
        return "ok"

    monkeypatch.setattr(server, "agent_turn", fake_turn)
    for model in ["model-a", "model-b"]:
        session_id = client.post("/sessions", json={"model": model}).json()["session_id"]
        client.post(f"/sessions/{session_id}/messages", json={"text": "hi"})
    assert used == ["model-a", "model-b"]

def start_session(client, workspace):
    session_id = client.post("/sessions").json()["session_id"]
    server.SESSIONS[session_id]["sandbox"].workspace = workspace
    return session_id


def test_fix_uses_the_coder(client, monkeypatch, tmp_path):
    (tmp_path / "test_cart.py").write_text("")
    tasks = []

    def fake_fix(task, sandbox, approve, on_tool, model=None):
        tasks.append(task)
        return "Fixed."

    monkeypatch.setattr(server, "fix", fake_fix)
    session_id = start_session(client, tmp_path)
    reply = client.post(f"/sessions/{session_id}/messages", json={"text": "/fix the total is wrong"}).json()["reply"]
    assert reply == "Fixed."
    assert tasks == ["the total is wrong"]
    assert server.SESSIONS[session_id]["message"][-1]["content"] == "Fixed."


def test_fix_needs_a_test_file(client, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "fix", None)          # calling it would crash
    session_id = start_session(client, tmp_path)
    reply = client.post(f"/sessions/{session_id}/messages", json={"text": "/fix"}).json()["reply"]
    assert "no tests" in reply


def test_a_working_session_is_not_expired(client, monkeypatch):
    monkeypatch.setattr(server, "SESSION_IDLE_TIMEOUT", -1)       # everything counts as idle
    busy = client.post("/sessions").json()["session_id"]
    server.SESSIONS[busy]["lock"].acquire()
    server.expire_idle_sessions()
    assert busy in server.SESSIONS
    server.SESSIONS[busy]["lock"].release()
    server.expire_idle_sessions()
    assert busy not in server.SESSIONS