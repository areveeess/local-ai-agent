import pytest
import shutil, subprocess
from tools import Sandbox, write_text
import tools

def docker_available():
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0

pytestmark = pytest.mark.skipif(not docker_available(), reason="Docker is not running")

@pytest.fixture
def sandbox(tmp_path):
    s = Sandbox(owner="test", workspace=tmp_path)
    s.start()
    yield s
    s.discard()

def test_run_code(sandbox):
    assert sandbox.run("2 + 2").strip() == "4"

def test_variables_persist(sandbox):
    sandbox.run("x = 42")
    assert sandbox.run("x * 2").strip() == "84"

def test_no_network(sandbox):
    result = sandbox.run(
        "import urllib.request\n"
        "urllib.request.urlopen('http://example.com', timeout=3)"
    )
    assert "Error" in result

def test_sees_its_own_workspace(sandbox):
    write_text(sandbox.workspace, "hello.txt", "hi from outside")
    result = sandbox.run("open('hello.txt').read()")
    assert "hi from outside" in result

def test_timeout_restarts_and_keeps_files(sandbox, monkeypatch):
    monkeypatch.setattr(tools, "SANDBOX_TIMEOUT", 2)
    write_text(sandbox.workspace, "keep.txt", "still here")

    result = sandbox.run("while True: pass")
    assert "Stopped" in result

    assert sandbox.run("2 + 2").strip() == "4"
    assert "still here" in sandbox.run("open('keep.txt').read()")

def test_can_import_workspace_files(sandbox):
    sandbox.run("import hello")          # fails: the file doesn't exist yet
    write_text(sandbox.workspace, "hello.py", "def greet(name):\n    return 'Hello, ' + name\n")
    assert "Hello, Ada" in sandbox.run("import hello\nhello.greet('Ada')")

def test_run_tests_reports_failures(sandbox):
    write_text(sandbox.workspace, "test_math.py", "def test_ok():\n    assert 1 + 1 == 2\n\ndef test_bad():\n    assert 1 + 1 == 3\n")
    assert "1 failed, 1 passed" in sandbox.run_tests()


def test_run_tests_stops_endless_tests(sandbox, monkeypatch):
    monkeypatch.setattr(tools, "TESTS_TIMEOUT", 2)
    write_text(sandbox.workspace, "test_loop.py", "def test_loop():\n    while True:\n        pass\n")
    assert "Stopped" in sandbox.run_tests()
    assert sandbox.run("2 + 2").strip() == "4"      # the Python session survived