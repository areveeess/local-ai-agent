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