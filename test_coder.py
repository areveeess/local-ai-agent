import pytest
import agent
from coder import fix, is_test_file, protect_tests, functions_in
from test_agent import FakeClient, tool_call, answer
from tools import write_text


class FakeSandbox:
    """Has a real folder but no Docker: the tests "pass" once cart.py contains the fix."""
    def __init__(self, workspace):
        self.workspace = workspace
        self.tests_passed = None

    def run_tests(self):
        self.tests_passed = "fixed" in (self.workspace / "cart.py").read_text()
        return "1 passed" if self.tests_passed else "1 failed"


def run_fix(tmp_path, monkeypatch, replies, approve=lambda n, a: True):
    write_text(tmp_path, "cart.py", "broken")
    fake = FakeClient(replies)
    monkeypatch.setattr(agent, "client", fake)
    log = []
    reply = fix("fix it", FakeSandbox(tmp_path), approve, lambda name, args, result: log.append(name))
    return reply, log, fake


EDIT = {"path": "cart.py", "old": "broken", "new": "fixed"}


def test_stopping_early_gets_a_reminder(tmp_path, monkeypatch):
    reply, log, _ = run_fix(tmp_path, monkeypatch, [
        tool_call("run_tests", {}),
        answer("Let's take a look at cart.py."),          # stops while the tests fail
        tool_call("read_file", {"path": "cart.py"}),
        tool_call("edit_file", EDIT),
        answer("Fixed it!"),                              # claims success without checking
        tool_call("run_tests", {}),
        answer("The total was wrong."),
    ])
    assert reply == "The total was wrong."
    assert log == ["run_tests", "reminder", "read_file", "edit_file", "reminder", "run_tests"]


def test_refusing_an_edit_ends_the_work(tmp_path, monkeypatch):
    reply, log, _ = run_fix(tmp_path, monkeypatch, [
        tool_call("run_tests", {}),
        tool_call("edit_file", EDIT),
        answer("You declined the edit."),
    ], approve=lambda name, args: name != "edit_file")
    assert reply == "You declined the edit."
    assert "reminder" not in log


def test_gives_up_after_three_reminders(tmp_path, monkeypatch):
    reply, log, fake = run_fix(tmp_path, monkeypatch, [answer("Let's see...")] * 4)
    assert log == ["reminder"] * 3
    assert fake.calls == 4

def test_failed_edit_does_not_count_as_a_change(tmp_path, monkeypatch):
    write_text(tmp_path, "cart.py", "broken")
    monkeypatch.setattr(agent, "client", FakeClient([
        tool_call("run_tests", {}),
        tool_call("edit_file", {"path": "cart.py", "old": "not in the file", "new": "x"}),
        answer("Done."),
        tool_call("edit_file", EDIT),
        tool_call("run_tests", {}),
        answer("Fixed."),
    ]))
    results = []
    fix("fix it", FakeSandbox(tmp_path), lambda n, a: True, lambda n, a, r: results.append((n, r)))
    reminders = [r for n, r in results if n == "reminder"]
    assert len(reminders) == 1 and "still failing" in reminders[0]

def test_only_test_files_are_protected():
    assert is_test_file("test_cart.py")
    assert is_test_file("tests/conftest.py")
    assert not is_test_file("cart.py")
    assert not is_test_file("latest_prices.py")      # has "test_" inside, but doesn't start with it


def test_protected_tool_refuses_tests_but_edits_code():
    def edit_file(path: str, old: str, new: str) -> str:
        return f"edited {path}"
    safe = protect_tests(edit_file)
    assert safe(path="cart.py", old="a", new="b") == "edited cart.py"
    with pytest.raises(ValueError):
        safe(path="test_cart.py", old="a", new="b")
    assert safe.__name__ == "edit_file"              # wraps kept the name


def test_must_read_a_file_before_changing_it(tmp_path, monkeypatch):
    reply, log, fake = run_fix(tmp_path, monkeypatch, [
        tool_call("edit_file", EDIT),          # hasn't read cart.py, so nothing changes
        tool_call("edit_file", EDIT),          # it has seen the file now, so this works
        tool_call("run_tests", {}),
        answer("Fixed."),
    ])
    assert reply == "Fixed."
    assert (tmp_path / "cart.py").read_text() == "fixed"

BUGGY = "def double(x):\n    return x + 2\n"
FIX_IN_REPLY = "Here is the fix:\n```python\ndef double(x):\n    fixed = x * 2\n    return fixed\n```"


def fix_from_reply(tmp_path, monkeypatch, approve):
    write_text(tmp_path, "cart.py", BUGGY)
    monkeypatch.setattr(agent, "client", FakeClient([
        tool_call("run_tests", {}),
        tool_call("read_file", {"path": "cart.py"}),
        answer(FIX_IN_REPLY),                  # writes the fix but never calls edit_file
        tool_call("run_tests", {}),
        answer("Fixed."),
    ]))
    return fix("fix it", FakeSandbox(tmp_path), approve, lambda name, args, result: None)


def test_code_in_the_reply_is_used(tmp_path, monkeypatch):
    assert fix_from_reply(tmp_path, monkeypatch, lambda n, a: True) == "Fixed."
    assert (tmp_path / "cart.py").read_text() == "def double(x):\n    fixed = x * 2\n    return fixed\n"


def test_code_in_the_reply_still_needs_approval(tmp_path, monkeypatch):
    fix_from_reply(tmp_path, monkeypatch, lambda name, args: name != "edit_file")
    assert (tmp_path / "cart.py").read_text() == BUGGY


def test_replies_without_usable_code_give_nothing():
    assert functions_in("I fixed it!") == {}
    assert functions_in("```python\ndef broken(:\n```") == {}

def test_model_is_told_when_its_code_was_not_used(tmp_path, monkeypatch):
    write_text(tmp_path, "cart.py", BUGGY)
    monkeypatch.setattr(agent, "client", FakeClient([
        tool_call("run_tests", {}),
        answer(FIX_IN_REPLY),                  # it hasn't read cart.py, so the code isn't used
        answer(FIX_IN_REPLY),                  # it has seen the file now
        tool_call("run_tests", {}),
        answer("Fixed."),
    ]))
    reminders = []
    fix("fix it", FakeSandbox(tmp_path), lambda n, a: True,
        lambda name, args, result: reminders.append(result) if name == "reminder" else None)
    assert "was not used" in reminders[0] and "return x + 2" in reminders[0]
    assert "was taken from your reply" in reminders[1]