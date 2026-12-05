# Local AI Agent

A tool-using AI agent harness built from scratch in Python. It runs fully on your own machine with [Ollama](https://ollama.com). No agent frameworks are used, only a hand-written agent loop, a plugin-style tool registry, **model-written code executed in isolated Docker containers**, a sandboxed file system, grounded Wikipedia research and human approval for destructive actions.

<!-- Record a short demo and uncomment the line below -->
<!-- ![demo](demo.gif) -->

## Features

- **Agent loop with multi-step tool use.** The model can chain several tools to answer one question (e.g. search, then read a page, then answer), with a round limit to stop runaway loops.
- **Conversation memory.** The full message history is resent every turn, because LLMs are stateless.
- **9 tools:**
  | Tool | What it does |
  |---|---|
  | `get_current_time` | Current weekday, date and time |
  | `add_numbers` | Exact arithmetic (LLMs are unreliable at maths) |
  | `list_files` | List files inside the workspace |
  | `read_file` | Read a file inside the workspace |
  | `write_file` | Create or replace a file (**needs approval**) |
  | `append_file` | Add to the end of a file without erasing anything |
  | `search_wiki` | Search Wikipedia for page titles |
  | `get_wiki_page` | Read a Wikipedia page, jumping to the redirected section or a keyword |
  | `run_python` | Run model-written Python in the session's Docker container and return what it prints (**needs approval**) |
- **Sandboxed code execution.** Each session gets one Docker container with no network and a memory limit. Every `run_python` call runs inside it with a time limit. Failures come back as readable messages (tracebacks, "out of memory", "timed out"), so the model can fix its code and try again.
- **Shared workspace.** The workspace folder is mounted into the container as `/work`. A file saved with `write_file` can be imported in Python, and files that Python creates show up in `list_files`.
- **Sandboxed file access.** The agent can only touch files inside `workspace/`.
- **Human-in-the-loop approval.** `write_file` and `run_python` pause and ask `allow? (y/n)` before running. Code is shown in a box with syntax colouring and line numbers, so it can actually be read before approving.
- **Error recovery.** Tool errors are sent back to the model instead of crashing the program, so the model can retry or explain.
- **Repeat-call detection.** The harness refuses to run the same tool with the same arguments twice in one question, which stops small models from looping.
- **Terminal UI with [rich](https://github.com/Textualize/rich).** A coloured prompt, a "thinking..." spinner while the model works, dimmed tool logs, a highlighted approval prompt, and answers rendered as Markdown (bold, lists, code).
- **Visible tool log.** Every tool call is shown with its arguments and result. Long results are shortened on screen, but the model still receives the full text.
- **Unit tests.** 14 pytest tests cover the sandbox, the file tools and the repeat detection. None of them need the LLM.

## How it works

```mermaid
flowchart TD
    U[User message] --> L[LLM: qwen2.5:7b via Ollama]
    L --> D{Tool call?}
    D -- no --> A[Show final answer]
    D -- yes --> S{Same call already made<br/>for this question?}
    S -- yes --> X[Tell the model to use the earlier result]
    S -- no --> P{Dangerous tool?}
    P -- yes --> Q[Ask user: allow? y/n]
    Q -- denied --> R[Send denial back to the model]
    Q -- allowed --> T[Run tool]
    P -- no --> T
    T --> R2[Send tool result back to the model]
    X --> L
    R --> L
    R2 --> L
```

1. The user's message is added to a `messages` list that holds the whole conversation.
2. The list is sent to the model along with every registered tool. Ollama builds each tool's schema from its **type hints and docstring**.
3. If the model replies with `tool_calls`, the harness checks each call against the calls already made for this question. A new call goes to `run_tool()`, which looks the tool up by name in the `TOOLS` registry, asks for approval if it's dangerous, and runs it with `func(**args)`. The result is appended as a `tool` message.
4. Steps 2–3 repeat until the model answers without a tool call, or the round limit (10) is reached.

Adding a new tool takes two steps: write a function with type hints and a clear docstring in `tools.py`, then add it to `TOOLS`.

### Project structure

```
local-ai-agent/
├── config.py        # settings: model, round limit, paths, system prompt, sandbox limits
├── tools.py         # safe_path helper, all 9 tools, sandbox start/stop, TOOLS registry, DANGEROUS set
├── agent.py         # the harness: main() loop, run_tool(), fingerprints()
├── test_tools.py    # tests for the sandbox and the tools
├── test_agent.py    # tests for repeat-call fingerprints
└── workspace/       # the only folder the agent can read and write
```

## Design decisions

### Safety

**Sandboxing by resolving paths, not by filtering strings.**
Blocking any path that contains `..` is not enough. It misses absolute paths like `C:/Users/.../passwords.txt` and wrongly blocks safe paths like `workspace/../workspace/notes.txt`. Instead, every path is joined onto the workspace folder, fully resolved with `Path.resolve()`, and then checked with `is_relative_to(WORKSPACE)`. The workspace is the model's whole world, so `../agent.py` is refused.

**Security lives in code, not in the model's judgement.**
During testing, the model sometimes refused suspicious paths on its own, but a different model or a prompt injection could just as easily make it call the tool. So every check is enforced by the harness.

**Make the safe action the easy action.**
To add one line with `write_file`, the model had to read, remember and rewrite the whole file, and in testing it wiped content this way. `append_file` makes adding a single step that cannot erase anything, so it doesn't need approval.

**Never trust model output.**
Models sometimes send numbers as strings (`"48213"`), invent tool names, or invent parameters that don't exist. Tools convert their own inputs, unknown tools return an error message, and every tool call runs inside a `try`/`except`.

### Running model-written code

**Why Docker, when there's already a file sandbox?**
`safe_path` works because my own code decides what happens: it only ever opens files inside the workspace. Code written by the model can do anything my user account can do (read files, delete things, use the network, run forever), and it can't be checked line by line. So it runs in a container: an isolated mini Linux system that can't see the host's files and is deleted afterwards.

**Every limit was tested by hand before it went into the tool.**

| Threat | Protection | How I checked it |
|---|---|---|
| reading or deleting my files | the container has its own file system | listing `/` inside it shows only Linux folders, nothing from my laptop |
| sending data out, downloading things | `--network none` | a request to example.com fails with "name resolution" |
| using up all the RAM | `--memory 256m` | a 500 MB string gets the container killed with exit code `137` |
| running forever | Linux `timeout` *inside* the container | `while True: pass` is stopped after 10 seconds (exit code `124`), and the next call still works |
| leftover containers | `docker rm -f` in a `finally` block | after `quit` or Ctrl+C, `docker ps` is empty |

**One container per session, not per call.**
The first version started a fresh `docker run --rm` container for every call, so anything the model made was gone by the next call. The model kept calling functions it had defined earlier and getting `NameError`s. Now `agent.py` starts one container when the session begins (`docker run -d ... sleep infinity`), each `run_python` call uses `docker exec` inside it, and a `try`/`finally` around the whole session deletes it at the end, even after a crash or Ctrl+C.

Testing this by hand showed something important: **files survive between `docker exec` calls, but variables don't.** Each `exec` starts a new Python process, and a process's memory disappears when it ends. The container lives on, but the processes inside it don't. So the model is told to save reusable functions in a file and import them.

**The timeout trap, twice.**
`subprocess.run(..., timeout=10)` only stops the `docker` *client* process. The code keeps running inside the Docker daemon, and in testing an infinite loop was still burning CPU minutes later. The first fix was to name each container and `docker kill` it on timeout. With one container per session, that would delete all of the model's files, so the time limit now runs *inside* the container with Linux's `timeout` command, which kills only the stuck process and exits with code `124`. `subprocess`'s own timeout stays as a backup, a few seconds longer, in case Docker itself hangs.

**Two file systems, joined by a mount.**
After the switch to a session container, the model saved `helpers.py` with `write_file`, then got `ModuleNotFoundError` when importing it in Python. The file tools write to `workspace/` on the host, and the container couldn't see that folder. Mounting it with `-v <workspace>:/work` makes them one folder, seen from both sides. Only that folder is shared, so the container still can't see anything else on the host.

**The mount opened a side door, so `run_python` now needs approval.**
With a writable mount, Python code could overwrite workspace files without ever going through `write_file`'s approval prompt. I considered three options: a read-only mount (safe, but code can't save anything), a writable mount with no approval (smooth, but it bypasses the permission system), or a writable mount with `run_python` added to `DANGEROUS`. I chose the third, so nothing changes my files without me seeing it first. Because approval only works if the code is readable, the prompt shows it with `rich.syntax.Syntax` (colours and line numbers) inside a `Panel`, instead of a one-line string full of `\n`.

**No command injection.**
The command is passed to `subprocess.run` as a list, so the model's code is always exactly one argument, whatever quotes or symbols it contains. Building one big command string would let code containing `"` or `;` run extra commands on the host.

**Turn exit codes into words.**
When code is killed for using too much memory, Python never gets to print a traceback, so the model would see nothing. The tool translates exit codes into messages: `137` becomes "used more than 256m of memory", `124` becomes "stopped after 10 seconds, check for infinite loops", and any other non-zero code comes back with the full traceback so the model can fix its code.

**"You printed nothing. Don't guess."**
Small models often forget to `print` the result. At first the tool just said "printed nothing", and the model answered from memory anyway, giving 9 vowels in "supercalifragilistic" instead of 8. The message now says that no result was seen, tells the model to wrap the value in `print(...)` and run again, and tells it not to guess. In testing, the model then kept correcting its code until it printed the real answer.

### Keeping the agent on track

**Tool results can guide the model.**
A small model sometimes repeated the same search 10 times. Adding a "next step" hint to `search_wiki`'s result made this much rarer. (This is also why prompt injection is dangerous: models follow instructions they find in tool results.)

**Repeat-call detection in the harness, not the prompt.**
Even with a hint in the tool result, a small model sometimes repeated an identical call. The harness now keeps a fingerprint of every call made while answering one question, and refuses to run an exact repeat. Instead it tells the model to use the earlier result, try a different tool or arguments, or answer. A fingerprint is the tool name plus the arguments as JSON with sorted keys (`json.dumps(args, sort_keys=True)`), because the model doesn't always send arguments in the same order. The set of fingerprints resets for each new user message, since asking the same thing again later can be legitimate.

### Research quality

**Search, then fetch, then focus (a small retrieval step).**
Early versions guessed exact page titles and returned only the intro paragraph, and the model filled the gaps with made-up facts. The research flow is now split into two tools: `search_wiki` finds candidate titles, and `get_wiki_page` reads one. Long pages are cut to a window around a `focus` keyword instead of always using the first 4000 characters, which keeps results within a small model's context window.

**Let the data choose the section, not the model.**
Many character names redirect to one huge list page. The model's `focus` guesses were unreliable: "stand" matched "to stand out", and once the model had guessed a wrong answer from memory, it used that wrong answer as the focus. But Wikipedia's API already reports which section a redirect points to (`tofragment`). `get_wiki_page` now decides where to start reading in this order: (1) the redirect section, found as a heading (`= Name =`) or as a list entry at the start of a line (`\nName (`); (2) the model's `focus`; (3) the start of the page. On the same question, the model still sent `focus: "Stand"`, but the tool went straight to the right entry and the answer was correct.

While debugging this, I found that the redirect section was there but my search pattern assumed a `===` heading, which list pages don't use. I confirmed it by calling the tool directly (`uv run python -c "..."`) and printing the raw redirect data, instead of guessing.

**Tell the model plainly that search results aren't answers.**
After a search, the model sometimes looked at the list of page titles and answered from memory, which gave wrong answers. Saying so in both `search_wiki`'s docstring and its result, *"These are only page titles, they do not contain the answer. You must call get_wiki_page on one of them before answering"*, made it fetch a page every time in repeated tests. Small models follow "must" plus a reason much better than a polite suggestion.

**Grounding rule.**
The system prompt tells the model to answer only from what the tools returned, and to say "I couldn't find it" otherwise. On the same question, the model went from confidently inventing a character's abilities to giving either a correct, sourced answer or an honest "not found".

### Interface and testing

**Treat tool and model output as data, not markup.**
`rich` reads `[...]` as style tags, so a file or Wikipedia page containing brackets could restyle or break the terminal output. Every value that comes from a tool or the model is passed through `rich.markup.escape()` before printing, and only the harness's own styling is left unescaped. Writing `[red]hello` to a file and reading it back shows the brackets as plain text.

**A spinner instead of streaming, on purpose.**
I tried streaming with `stream=True`. It works, but tool calls arrive in one chunk and must be collected rather than read from the final chunk, and Markdown has to be redrawn as the text grows. I chose a "thinking..." spinner and a single, fully rendered Markdown answer instead, because it looks cleaner and keeps the loop simpler.

**Tests that don't need the LLM.**
The model is unpredictable, so the parts that must never break are tested directly with pytest. File-tool tests use pytest's `tmp_path` fixture and `monkeypatch` to point the workspace at a fresh temporary folder, so tests never touch real files and never leave anything behind.

## Limitations

These are things I've observed and haven't solved yet:

- **Small models still hallucinate.** Even with grounding, `qwen2.5:7b` sometimes mixes its own (possibly wrong) knowledge into answers, especially on multi-hop questions that need several facts connected together. Example: with the correct Wikipedia entry in front of it, the model named Johnny Joestar's Stand correctly (Tusk, all four Acts), but in the same answer called him "the son of Jonathan Joestar". That claim isn't in the source, and it's wrong.
- **Keyword focus is naive.** When there's no redirect section to use, `focus` takes the first match, so a generic word like "stand" can land on "to stand out" instead of the relevant section. When that happens, the model can misread the wrong section (for example, giving one character's ability to another).
- **Partial answers.** For a two-part question, the model sometimes answers only one part, even when the source covers both.
- **Variables don't survive between `run_python` calls.** Files do, but each call is a new Python process. The model sometimes forgets this and calls a function it defined in an earlier call.
- **The model often forgets to `print`.** The "printed nothing, don't guess" message gets it to fix its code, but that costs an extra round (and an extra approval) almost every time.
- **Lots of approvals.** Every code run asks for approval, which is safe but adds up over a long session.
- **Quotes in the question can break tool calls.** Asking to count the vowels in `"supercalifragilistic"` (with quotes) made the model produce a tool call that couldn't be read, so the reply was empty. The same question without quotes worked. The harness now shows a warning instead of printing nothing.
- **Approval fatigue.** A permission prompt only helps if the user actually reads it. It's easy to press `y` on a bad write.
- **Wrong tool choice.** The model sometimes uses `write_file` when `append_file` was the right tool.
- **Single user, terminal only.** There's no persistent memory between sessions and no web interface yet.

## Setup

**Requirements:** [Ollama](https://ollama.com), [uv](https://docs.astral.sh/uv/) and [Docker Desktop](https://www.docker.com/products/docker-desktop/) (it must be running for `run_python` to work). uv installs the right Python version for you.

```bash
# 1. Download the model (about 4.7 GB) and the sandbox image
ollama pull qwen2.5:7b
docker pull python:3.12-slim

# 2. Get the code
git clone https://github.com/areveeess/local-ai-agent.git
cd local-ai-agent

# 3. Install dependencies
uv sync

# 4. Run
uv run agent.py
```

Type `quit` to exit. The agent can only read and write files inside the `workspace/` folder, which also appears as `/work` inside the code sandbox. The sandbox container is created when the agent starts and deleted when it exits.

**Example prompts:**
```
what files do I have?
who is johnny joestar and what is his stand?
add "buy milk" to todo.txt
add 5 + 7, then add 100 to that
use python to calculate the 30th fibonacci number
```

## Tests

```bash
uv run pytest
```

14 tests, which run in under a second without the LLM:
- **Sandbox:** blocks `../../` traversal and absolute paths, and allows tricky but safe paths like `../workspace/notes.txt`
- **File tools:** write, read, append, overwrite, missing files and listing, each run in an isolated temporary folder
- **Repeat detection:** fingerprints ignore argument order, and differ when the tool or the arguments differ

## Roadmap

- [x] Split the code into modules (config, tools, harness)
- [x] Unit tests for the tools that don't depend on the LLM
- [x] Detect repeated identical tool calls in the harness
- [x] Use Wikipedia's redirect section as the focus automatically
- [x] Terminal UI: colours, a "thinking" spinner, Markdown answers
- [x] Run model-written code in isolated Docker containers
- [x] One container per session, with the workspace mounted, so files survive between calls
- [ ] A persistent Python process, so variables survive too and the last value is shown automatically (like Jupyter)
- [ ] Web backend: submit tasks over HTTP
- [ ] Deploy to a cloud server, with a swappable model backend
- [ ] Ask the model to cite which tool result each claim came from

## Built with

Python · [Ollama](https://ollama.com) · [qwen2.5:7b](https://ollama.com/library/qwen2.5) · [httpx](https://www.python-httpx.org/) · [rich](https://github.com/Textualize/rich) · [Docker](https://www.docker.com/) · [pytest](https://pytest.org) · [uv](https://docs.astral.sh/uv/) · Wikipedia API