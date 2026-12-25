from config import (
    URL,
    WORKSPACE,
    HEADERS,
    SANDBOX_MEMORY,
    SANDBOX_TIMEOUT,
    SANDBOX_IMAGE,
    HERE,
    SANDBOX_PIDS,
    TESTS_TIMEOUT
)
from pathlib import Path
from datetime import datetime
import subprocess
import uuid
import httpx
import json
import ast
import threading
import queue
import shutil
import os
import re
import difflib

# helper, not a tool: keeps all file access inside the workspace
def safe_path(workspace: Path, path: str) -> Path:
    p = (workspace / path).resolve()
    if not (p.is_relative_to(workspace.resolve())):
        raise ValueError(
            "the path of the file is outside the workspace, hence not allowed"
        )
    return p


def _read_lines(proc, q):
    for line in proc.stdout:
        q.put(line)
    q.put("")

# helper: marks text the user didn't write, so the model can tell it apart from instructions
def untrusted(text: str) -> str:
    text = re.sub(r"</?untrusted>", "[removed]", text, flags=re.IGNORECASE)
    return f"<untrusted>\n{text}\n</untrusted>"


def get_wiki_page(title: str, focus: str = "") -> str:
    """reads the Wikipedia page, using a title from search_wiki, focus is optional: a specific name or keyword to jump to in a long page (e.g. a character's name). Avoid common words."""
    response = httpx.get(
        URL,
        params={
            "action": "query",
            "prop": "extracts",
            "explaintext": 1,
            "redirects": 1,
            "titles": title,
            "format": "json",
        },
        headers=HEADERS,
    )
    data = response.json()
    redirects = data["query"].get("redirects", [])
    page = list(data["query"]["pages"].values())[0]
    result = page.get("extract")
    if not (result):
         raise ValueError(
            f"There is no Wikipedia page titled '{title}'. "
            "Use one of the exact titles from search_wiki's results, "
            "or call search_wiki again with different keywords."
        )
    idx = -1
    if redirects:
        fragment = redirects[0].get("tofragment")
        if fragment:
            idx = result.find(f"= {fragment} =")
            if idx == -1:
                idx = result.find(f"\n{fragment} (")
    if idx == -1 and focus:
        idx = result.lower().find(focus.lower())
    if idx != -1:
        return untrusted(result[max(0, idx - 500) : idx + 3500])
    else:
        if (focus):
            return f"'{focus}' was not found on this page. Here is the start of the page instead:\n" + untrusted(result[:4000])
        return untrusted(result[:4000])

def search_wiki(topic: str) -> str:
    """use this first to search for pages about peoples, places, or things on wikipedia and find titles. use short keywords, not questions. If the topic is an exact page title, the page content comes back directly. Otherwise, you get a list of titles and must call get_wiki_page before answering."""
    try:
        return get_wiki_page(topic)
    except ValueError:
        pass
    response = httpx.get(
        URL,
        params={
            "action": "query",
            "list": "search",
            "srsearch": topic,
            "format": "json",
        },
        headers=HEADERS,
    )
    result = response.json()["query"]["search"]
    if not (result):
        raise ValueError(f"{topic} not found in any pages of wikipedia")
    titles = []
    for r in result[:5]:
        titles.append(r["title"])
    return (
        "\n".join(titles)
        + "\nThese are only page titles, they do not contain the answer. You must call the get_wiki_page with the most relevant title before answering. the focus is optional, only for jumping to a specific name or section in a long page."
    )





def get_current_time() -> str:
    """returns a nicely formatted string with the weekday, date and time, use this only when user asks about current time or you need to know today's date or time."""
    now = datetime.now()
    return now.strftime("Day: %A, Date: %d %B %Y,Time: %H:%M")


def add_numbers(num1: int, num2: int) -> int:
    """takes two integers and returns their sum"""
    return int(num1) + int(num2)


def read_text(workspace: Path, path: str) -> str:
    p = safe_path(workspace, path)
    with open(p, "r", encoding="utf-8") as f:
        text = f.read()
    return text


def list_dir(workspace: Path, path: str = "") -> str:
    loc = safe_path(workspace, path)
    lst = []
    for item in loc.iterdir():
        if item.is_dir():
            lst.append("/" + item.name)
        else:
            lst.append(item.name)
    a = "\n".join(lst)
    return a


def write_text(workspace: Path, path: str, content: str) -> str:
    data = content.encode("utf-8")          # fails here, before the file is touched
    p = safe_path(workspace, path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)                      # save the bytes you already made
    return f"wrote {len(content)} characters to {path}"

def syntax_error(code: str) -> str:
    """Return what is wrong with the code, or "" if it is valid Python."""
    try:
        compile(code, "<edit>", "exec") 
    except SyntaxError as e:
        return f"{e.msg} on line {e.lineno}"
    return ""

def tidy(text):
    """Remove the spaces around each line, so indentation doesn't affect the comparison."""
    return "\n".join(line.strip() for line in text.splitlines())


def closest_lines(text, old):
    """Return the part of text that looks most like old, or "" if nothing is close."""
    lines = text.splitlines()
    size = len(old.splitlines())
    blocks = {}
    for i in range(len(lines) - size + 1):
        block = "\n".join(lines[i:i + size])
        blocks[tidy(block)] = block      # store: tidied text -> original text
    best = difflib.get_close_matches(tidy(old), blocks, n=1, cutoff=0.5)
    return blocks[best[0]] if best else ""      # look up: tidied text -> original text


def edit_text(workspace: Path, path: str, old: str, new: str) -> str:
    if not old:
        raise ValueError("old can't be empty. Send the exact text you want to replace.")
    if old == new:
        raise ValueError("old and new are the same, so this would change nothing. Send the changed text as new.")
    text = read_text(workspace, path)
    count = text.count(old)
    if count == 0:
        hint = closest_lines(text, old)       # the file's text, and what the model sent
        if hint:
            raise ValueError(f"That text was not found in {path}. The closest text in the file is:\n{untrusted(hint)}\nIf that's what you meant, call edit_file again with old copied exactly from it, including quotes and spaces.")
        raise ValueError(f"That text was not found in {path}. Call read_file to see the current contents, then copy the text exactly, including spaces and line breaks.")
    if count > 1:
        raise ValueError(f"That text appears {count} times in {path}, so it's unclear which one to change. Send it again with more surrounding lines, so that only one place matches.")
    updated = text.replace(old, new)                                  # the text with old replaced by new
    if path.endswith(".py") and not syntax_error(text):
        problem = syntax_error(updated)                # check the new version
        if problem:
            advice = ""
            if "unterminated" in problem:
                advice = " To put a line break inside a Python string, write it as backslash n, not as a real new line."
            raise ValueError(f"Not saved, because this edit would break {path}: {problem}.{advice}")
    write_text(workspace, path, updated)
    return f"edited {path}"

def search_text(workspace: Path, query: str) -> str:
    if not query:
        raise ValueError("query can't be empty. Send the text you want to find.")
    base = workspace.resolve()
    matches = []
    for file in sorted(base.rglob("*")):
        if not file.is_file() or "__pycache__" in file.parts:
            continue
        if not file.resolve().is_relative_to(base):
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        name = file.relative_to(base).as_posix()
        for number, line in enumerate(text.splitlines(), start=1):    
            if query.lower() in line.lower():                         
                matches.append(f"{name}:{number}: {line.strip()[:200]}") 
            if len(matches) == 50:
                return "\n".join(matches) + "\n(stopped at 50 matches, use a more specific query)"
    if not matches:
        return f"No match for '{query}'. Try a shorter or different word, or call list_files to see what's there."
    return "\n".join(matches)


def append_text(workspace: Path, path: str, content: str) -> str:
    p = safe_path(workspace, path)
    if not p.is_file():                             # is it an existing file?
        raise ValueError(f"{path} doesn't exist yet, so there is nothing to add to. Use write_file to create it.")
    existing = p.read_text(encoding="utf-8")
    if existing and not existing.endswith("\n"):
        content = "\n" + content            # start on a new line instead of joining the last one
    with open(p, "a", encoding="utf-8") as f:
        f.write(content)
    return f"appended {len(content)} characters to {path}"

class SandboxGone(Exception):
    """The session was deleted while the agent was still working."""

class Sandbox:
    def __init__(self, session_id = None, owner = "cli", workspace=None):
        if session_id is None:
            session_id = uuid.uuid4().hex[:8]
        self.name = f"agent-{owner}-{session_id}"
        self.workspace = workspace or (WORKSPACE / owner / session_id)
        self.repl = None
        self.output = None
        self.tests_passed = None      # True, False, or None if the tests need running
        self.discarded = False

    def start(self):
        if self.discarded:
            raise SandboxGone("This session was deleted.")
        self.workspace.mkdir(parents=True, exist_ok=True)
        user_args = []
        if hasattr(os, "getuid"):
            user_args = ["--user", f"{os.getuid()}:{os.getgid()}"]
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--pull",
                "never",
                "--name",
                self.name,
                "--network",
                "none",
                "--pids-limit",
                SANDBOX_PIDS,
                "--memory",
                SANDBOX_MEMORY,
                "-w",
                "/work",
                "-v",
                f"{(HERE / 'repl.py').resolve()}:/sandbox/repl.py:ro",
                "-v",
                f"{self.workspace.resolve()}:/work",
                "--cpus",
                "1",
                "--cap-drop",
                "ALL",
                *user_args,
                "--security-opt",
                "no-new-privileges",
                SANDBOX_IMAGE,
                "sleep",
                "infinity",
            ],
            capture_output=True,
            check=True,
        )
        self.repl = subprocess.Popen(
            ["docker", "exec", "-i", self.name, "python", "-u", "/sandbox/repl.py"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.output = queue.Queue()
        threading.Thread(
            target=_read_lines, args=(self.repl, self.output), daemon=True
        ).start()

    def stop(self):
        if self.name:
            subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)

    def restart(self):
        self.stop()
        self.start()

    def discard(self):
        self.discarded = True
        self.stop()
        shutil.rmtree(self.workspace, ignore_errors=True)

    def run(self, code: str) -> str:
        if "\n" not in code and "\\n" in code:
            try:
                ast.parse(code)
            except SyntaxError:
                repaired = code.replace("\\n", "\n")
                try:
                    ast.parse(repaired)
                    code = repaired
                except SyntaxError:
                    pass

        self.repl.stdin.write(json.dumps({"code": code}) + "\n")
        self.repl.stdin.flush()

        try:
            line = self.output.get(timeout=SANDBOX_TIMEOUT)
        except queue.Empty:
            self.restart()
            return f"Stopped: the code ran for more than {SANDBOX_TIMEOUT} seconds. The Python session was restarted, so ALL variables, functions and imports are gone. Files in /work are still there. Re-run any setup you need, then try faster code or check for infinite loops."

        if line == "":
            self.restart()
            return f"The Python process crashed, most likely because the code used more than {SANDBOX_MEMORY} of memory. The Python session was restarted, so ALL variables, functions and imports are gone. Files in /work are still there. Re-run any setup you need, then try code that uses less memory."

        reply = json.loads(line)

        output = reply["output"]
        if reply["error"]:
            output += reply["error"]

        if not output.strip():
            return "Ran successfully (no output)."

        if len(output) > 4000:
            output = output[:4000] + "\n[the output was cut off after 4000 characters]"

        return output

    def run_tests(self) -> str:
        result = subprocess.run(
            ["docker", "exec", "-e", "PYTHONDONTWRITEBYTECODE=1", self.name,
             "timeout", "-k", "5", str(TESTS_TIMEOUT),
             "python", "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.tests_passed = result.returncode == 0
        if result.returncode in (124, 137):
            return f"Stopped: the tests ran for more than {TESTS_TIMEOUT} seconds or used too much memory. Look for an endless loop in the code or the tests, fix it, then run them again."
        output = result.stdout + result.stderr
        return output[-4000:]


DANGEROUS = {"write_file", "edit_file", "run_python", "run_tests"}


def make_tools(sandbox) -> dict:
    ws = sandbox.workspace

    def read_file(path: str) -> str:
        """reads a text file using its name from the workspace folder where path is relative to workspace and returns its content. use this when the user asks about a file"""
        return untrusted(read_text(ws, path))

    def list_files(path: str = "") -> str:
        """lists all the file available in the workspace from an optional folder inside the workspace, which defaults to the workspace itself."""
        return list_dir(ws, path)

    def write_file(path: str, content: str) -> str:
        """Write text to a file in the workspace (path is relative to the workspace). Warning: this REPLACES the file's entire contents if it already exists. To add to a file, use append_file."""
        return write_text(ws, path, content)

    def append_file(path: str, content: str) -> str:
        """Add text to the END of a file without erasing anything. Use this whenever the user wants to add something (a task, a line, a note) to a file. Path is relative to the workspace."""
        return append_text(ws, path, content)

    def run_python(code: str) -> str:
        """Run Python code in this session's isolated sandbox, like a notebook. Variables, functions and imports are KEPT between calls, so you can build on earlier code. The value of the last line is shown automatically (no print needed), and print() output comes back too. There is no internet, so don't try to download anything. The current folder (/work) is the same folder the file tools use: files made with write_file can be imported here, and files saved here show up in list_files. Use this for calculations, data processing or testing code."""
        return sandbox.run(code)

    def edit_file(path: str, old: str, new: str) -> str:
        """Change part of an existing file. Replaces the exact text in old with new and leaves the rest of the file alone. Read the file first. old must match exactly, including spaces and line breaks, and must appear only once. Prefer this over write_file for changing an existing file."""
        return edit_text(ws, path, old, new)

    def search_code(query: str) -> str:
        """Find text in all the workspace files. Returns each match as file:line: text. Use this to find where something is defined or used, instead of opening files one by one. Ignores upper and lower case."""
        return untrusted(search_text(ws, query))

    def run_tests() -> str:
        """Run all the pytest tests in the workspace and return the results. Use this after changing code, to check that it works."""
        return untrusted(sandbox.run_tests())

    return {
        "add_numbers": add_numbers,
        "read_file": read_file,
        "get_current_time": get_current_time,
        "list_files": list_files,
        "search_wiki": search_wiki,
        "get_wiki_page": get_wiki_page,
        "write_file": write_file,
        "append_file": append_file,
        "run_python": run_python,
        "edit_file":edit_file,
        "search_code":search_code,
        "run_tests":run_tests,
    }