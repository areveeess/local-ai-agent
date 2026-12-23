from agent import fingerprints
import json
import httpx
from types import SimpleNamespace
from openai import BadRequestError
from openai.types.chat import ChatCompletionMessage
import agent
from agent import agent_turn


class FakeClient:
    """Stands in for the OpenAI client and returns scripted replies, one per call."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):      # lets a test script an error
            raise reply
        return SimpleNamespace(choices=[SimpleNamespace(message=reply)])


def tool_call(name, args, call_id="call_1"):
    """A model reply that asks to run one tool."""
    return ChatCompletionMessage.model_validate({
        "role": "assistant",
        "content": None,
        "tool_calls": [{
            "id": call_id,
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)},
        }],
    })


def answer(text):
    """A model reply with a final answer and no tool calls."""
    return ChatCompletionMessage.model_validate({"role": "assistant", "content": text})


def bad_request(text):
    """The error Groq raises when it rejects a tool call."""
    response = httpx.Response(400, request=httpx.Request("POST", "http://test"))
    return BadRequestError(text, response=response, body=None)


def add(a: int, b: int) -> int:
    """adds two numbers"""
    return a + b

def test_same_arguments_with_different_order():
    assert fingerprints("get_wiki_page",{"title": "x", "focus": "y"}) == fingerprints("get_wiki_page",{"focus": "y", "title": "x"})
    
def test_different_name_with_same_arguments():    
    assert fingerprints("get_wiki_page",{"title": "x", "focus": "y"}) != fingerprints("search_wiki",{"focus": "y", "title": "x"})

def test_same_name_with_different_arguments():    
    assert fingerprints("get_wiki_page",{"title": "x", "focus": "y"}) != fingerprints("get_wiki_page",{"title": "y", "focus": "x"})

def test_runs_tool_then_answers(monkeypatch):
    fake = FakeClient([tool_call("add", {"a": 2, "b": 3}), answer("It's 5")])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "what is 2+3?", {"add": add},
                       approve=lambda n, a: True, on_tool=lambda *x: None)

    assert reply == "It's 5"
    assert fake.calls == 2
    assert {"role": "tool", "content": "5", "tool_call_id": "call_1"} in messages

def test_unknown_tool(monkeypatch):
    fake = FakeClient([tool_call("delete_everything", {}), answer("sorry")])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "delete it all", {"add": add},
                       approve=lambda n, a: True, on_tool=lambda *x: None)

    assert reply == "sorry"
    assert {"role": "tool", "content": "unknown tool", "tool_call_id": "call_1"} in messages


def test_denied_tool_does_not_run(monkeypatch):
    ran = []

    def write_file(path: str, content: str) -> str:
        """writes a file"""
        ran.append(path)
        return "written"

    fake = FakeClient([
        tool_call("write_file", {"path": "a.txt", "content": "hi"}),
        answer("ok, I won't"),
    ])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "write a file", {"write_file": write_file},
                       approve=lambda n, a: False, on_tool=lambda *x: None)

    assert ran == []                     # the tool never ran
    assert reply == "ok, I won't"
    assert any(m["role"] == "tool" and "chose not to allow" in m["content"] for m in messages)


def test_repairs_rejected_call_once(monkeypatch):
    fake = FakeClient([bad_request("tool call validation failed"), answer("fixed")])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "hi", {"add": add},
                       approve=lambda n, a: True, on_tool=lambda *x: None)

    assert reply == "fixed"
    assert fake.calls == 2
    assert any(m["role"] == "user" and "rejected" in m["content"] for m in messages)


def test_gives_up_after_second_rejection(monkeypatch):
    fake = FakeClient([
        bad_request("tool call validation failed"),
        bad_request("tool call validation failed"),
    ])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "hi", {"add": add},
                       approve=lambda n, a: True, on_tool=lambda *x: None)

    assert "error" in reply
    assert fake.calls == 2               # one repair attempt, not an endless retry


def test_stops_after_max_rounds(monkeypatch):
    monkeypatch.setattr(agent, "MAX_ROUNDS", 3)
    fake = FakeClient([
        tool_call("add", {"a": 1, "b": 1}, call_id="call_1"),
        tool_call("add", {"a": 2, "b": 2}, call_id="call_2"),
        tool_call("add", {"a": 3, "b": 3}, call_id="call_3"),
    ])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "keep going", {"add": add},
                       approve=lambda n, a: True, on_tool=lambda *x: None)

    assert reply == "(stopped: too many rounds)"
    assert fake.calls == 3

def test_repairs_malformed_json_call(monkeypatch):
    fake = FakeClient([bad_request("Failed to parse tool call arguments as JSON"), answer("fixed")])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    reply = agent_turn(messages, "hi", {"add": add},
                       approve=lambda n, a: True, on_tool=lambda *x: None)

    assert reply == "fixed"
    assert fake.calls == 2

def test_call_can_repeat_only_after_a_change(monkeypatch):
    ran = []

    def run_tests() -> str:
        """runs the tests"""
        ran.append("tests")
        return "1 passed"

    def edit_file(path: str) -> str:
        """edits a file"""
        ran.append("edit")
        return "edited"

    fake = FakeClient([
        tool_call("run_tests", {}, call_id="call_1"),
        tool_call("run_tests", {}, call_id="call_2"),            # nothing changed: blocked
        tool_call("edit_file", {"path": "a.py"}, call_id="call_3"),
        tool_call("run_tests", {}, call_id="call_4"),            # the file changed: allowed
        answer("fixed"),
    ])
    monkeypatch.setattr(agent, "client", fake)
    messages = [{"role": "system", "content": "test"}]

    agent_turn(messages, "fix it", {"run_tests": run_tests, "edit_file": edit_file},
               approve=lambda n, a: True, on_tool=lambda *x: None)

    assert ran == ["tests", "edit", "tests"]