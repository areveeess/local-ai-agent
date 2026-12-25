import pytest
from fastapi.testclient import TestClient
import server
import threading
import time

class FakeSandbox:
    """Stands in for the Docker sandbox, so these tests don't need Docker."""
    def __init__(self, session_id, owner):
        self.workspace = None
        self.discarded = False

    def start(self):
        pass

    def discard(self):
        self.discarded = True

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

def upload(client, session_id, path="cart.py", content="x = 1"):
    return client.post(f"/sessions/{session_id}/files", json={"path": path, "content": content}).status_code


def test_upload_saves_a_file(client, tmp_path):
    session_id = start_session(client, tmp_path)
    assert upload(client, session_id) == 200
    assert (tmp_path / "cart.py").read_text() == "x = 1"


def test_upload_stays_inside_the_workspace(client, tmp_path):
    workspace = tmp_path / "session"
    workspace.mkdir()
    session_id = start_session(client, workspace)
    assert upload(client, session_id, path="../outside.py") == 400
    assert not (tmp_path / "outside.py").exists()


def test_upload_limits(client, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "MAX_FILE_SIZE", 5)
    monkeypatch.setattr(server, "MAX_FILES", 1)
    session_id = start_session(client, tmp_path)
    assert upload(client, session_id, content="x" * 6) == 413      # too big
    assert upload(client, session_id, path="a.py") == 200
    assert upload(client, session_id, path="b.py") == 409          # too many files
    assert upload(client, session_id, path="a.py") == 200          # replacing a file is fine


def test_no_uploads_while_the_agent_is_working(client, tmp_path):
    session_id = start_session(client, tmp_path)
    server.SESSIONS[session_id]["lock"].acquire()
    assert upload(client, session_id) == 409

def test_deleting_a_session_stops_the_agent(client, monkeypatch, tmp_path):
    steps = []

    def fake_turn(messages, text, tools, approve, on_tool, model=None):
        client.delete(f"/sessions/{session_id}")        # deleted while the agent is working
        steps.append("before")
        on_tool("read_file", {}, "")
        steps.append("after")

    monkeypatch.setattr(server, "agent_turn", fake_turn)
    session_id = start_session(client, tmp_path)
    assert client.post(f"/sessions/{session_id}/messages", json={"text": "hi"}).status_code == 404
    assert steps == ["before"]

def wait_for_request(client, session_id):
    """Ask the server what is waiting for approval until there is something."""
    for _ in range(100):
        pending = client.get(f"/sessions/{session_id}/pending").json()["pending"]
        if pending:
            return pending
        time.sleep(0.02)
    raise AssertionError("nothing asked for approval")


def test_a_late_yes_cannot_approve_the_next_request(client, monkeypatch, tmp_path):
    answers = []

    def fake_turn(messages, text, tools, approve, on_tool, model=None):
        monkeypatch.setattr(server, "APPROVAL_TIMEOUT", 0.3)
        answers.append(approve("run_python", {}))       # nobody answers this one in time
        monkeypatch.setattr(server, "APPROVAL_TIMEOUT", 5)
        answers.append(approve("write_file", {}))
        return "ok"

    monkeypatch.setattr(server, "agent_turn", fake_turn)
    session_id = start_session(client, tmp_path)
    path = f"/sessions/{session_id}"
    turn = threading.Thread(target=client.post, args=(path + "/messages",), kwargs={"json": {"text": "hi"}})
    turn.start()
    first = wait_for_request(client, session_id)
    time.sleep(0.5)                                     # the first request times out
    second = wait_for_request(client, session_id)

    assert client.post(path + "/approve", json={"id": first["id"], "allow": True}).status_code == 409
    assert client.post(path + "/approve", json={"id": second["id"], "allow": False}).status_code == 200
    turn.join()
    assert answers == [False, False]