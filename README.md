# Local AI Agent

A tool-using AI agent harness built from scratch in Python. It runs fully on your own machine with [Ollama](https://ollama.com). No agent frameworks are used, only a hand-written agent loop, a plugin-style tool registry, a sandboxed file system, grounded Wikipedia research and human approval for destructive actions.

<!-- Record a short demo and uncomment the line below -->
<!-- ![demo](demo.gif) -->

## Features

- **Agent loop with multi-step tool use.** The model can chain several tools to answer one question (e.g. search, then read a page, then answer), with a round limit to stop runaway loops.
- **Conversation memory.** The full message history is resent every turn, because LLMs are stateless.
- **8 tools:**
  | Tool | What it does |
  |---|---|
  | `get_current_time` | Current weekday, date and time |
  | `add_numbers` | Exact arithmetic (LLMs are unreliable at maths) |
  | `list_files` | List files inside the workspace |
  | `read_file` | Read a file inside the workspace |
  | `write_file` | Create or replace a file (**needs approval**) |
  | `append_file` | Add to the end of a file without erasing anything |
  | `search_wiki` | Search Wikipedia for page titles |
  | `get_wiki_page` | Read a Wikipedia page, optionally jumping to a keyword |
- **Sandboxed file access.** The agent can only touch files inside `workspace/`.
- **Human-in-the-loop approval.** Destructive tools pause and ask `allow? (y/n)` before running.
- **Error recovery.** Tool errors are sent back to the model instead of crashing the program, so the model can retry or explain.
- **Visible tool log.** Every tool call is printed with its arguments and result.

## How it works

```mermaid
flowchart TD
    U[User message] --> L[LLM: qwen2.5:7b via Ollama]
    L --> D{Tool call?}
    D -- no --> A[Print final answer]
    D -- yes --> P{Dangerous tool?}
    P -- yes --> Q[Ask user: allow? y/n]
    Q -- denied --> R[Send denial back to the model]
    Q -- allowed --> T[Run tool]
    P -- no --> T
    T --> R2[Send tool result back to the model]
    R --> L
    R2 --> L
```

1. The user's message is added to a `messages` list that holds the whole conversation.
2. The list is sent to the model along with every registered tool. Ollama builds each tool's schema from its **type hints and docstring**.
3. If the model replies with `tool_calls`, the harness looks up each tool by name in the `TOOLS` registry, runs it with `func(**args)`, and appends the result as a `tool` message.
4. Steps 2–3 repeat until the model answers without a tool call, or the round limit (10) is reached.

Adding a new tool takes two steps: write a function with type hints and a clear docstring, then add it to `TOOLS`.

## Design decisions

**Sandboxing by resolving paths, not by filtering strings.**
Blocking any path that contains `..` is not enough. It misses absolute paths like `C:/Users/.../passwords.txt` and wrongly blocks safe paths like `workspace/../workspace/notes.txt`. Instead, every path is joined onto the workspace folder, fully resolved with `Path.resolve()`, and then checked with `is_relative_to(WORKSPACE)`. The workspace is the model's whole world, so `../agent.py` is refused.

**Security lives in code, not in the model's judgement.**
During testing, the model sometimes refused suspicious paths on its own, but a different model or a prompt injection could just as easily make it call the tool. So every check is enforced by the harness.

**Search, then fetch, then focus (a small retrieval step).**
Early versions guessed exact page titles and returned only the intro paragraph, and the model filled the gaps with made-up facts. The research flow is now split into two tools: `search_wiki` finds candidate titles, and `get_wiki_page` reads one. Long pages are cut to a window around a `focus` keyword instead of always using the first 4000 characters, which keeps results within a small model's context window.

**Grounding rule.**
The system prompt tells the model to answer only from what the tools returned, and to say "I couldn't find it" otherwise. On the same question, the model went from confidently inventing a character's abilities to giving either a correct, sourced answer or an honest "not found".

**Make the safe action the easy action.**
To add one line with `write_file`, the model had to read, remember and rewrite the whole file, and in testing it wiped content this way. `append_file` makes adding a single step that cannot erase anything, so it doesn't need approval.

**Tool results can guide the model.**
A small model sometimes repeated the same search 10 times. Adding a "next step" hint to `search_wiki`'s result fixed it in one change. (This is also why prompt injection is dangerous: models follow instructions they find in tool results.)

**Never trust model output.**
Models sometimes send numbers as strings (`"48213"`), invent tool names, or invent parameters that don't exist. Tools convert their own inputs, unknown tools return an error message, and every tool call runs inside a `try`/`except`.

## Limitations

These are things I've observed and haven't solved yet:

- **Small models still hallucinate.** Even with grounding, `qwen2.5:7b` sometimes mixes its own (possibly wrong) knowledge into answers, especially on multi-hop questions that need several facts connected together.
- **Keyword focus is naive.** `focus` uses the first match, so a generic word like "stand" can land on "to stand out" instead of the relevant section.
- **Approval fatigue.** A permission prompt only helps if the user actually reads it. It's easy to press `y` on a bad write.
- **Wrong tool choice.** The model sometimes uses `write_file` when `append_file` was the right tool.
- **Single user, terminal only.** There's no streaming output, no persistent memory between sessions, and no web interface yet.

## Setup

**Requirements:** [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/). uv installs the right Python version for you.

```bash
# 1. Download the model (about 4.7 GB)
ollama pull qwen2.5:7b

# 2. Get the code
git clone https://github.com/areveeess/local-ai-agent.git
cd local-ai-agent

# 3. Install dependencies
uv sync

# 4. Run
uv run agent.py
```

Type `quit` to exit. The agent can only read and write files inside the `workspace/` folder.

**Example prompts:**
```
what files do I have?
who is johnny joestar and what is his stand?
add "buy milk" to todo.txt
add 5 + 7, then add 100 to that
```

## Roadmap

- [ ] Terminal UI: colours, a "thinking" spinner, streaming responses
- [ ] Detect repeated identical tool calls in the harness
- [X] Unit tests for the tools that don't depend on the LLM
- [X] Split the code into modules (tools, harness, config)
- [ ] Run as a web API in the cloud, with a swappable model backend
- [ ] Ask the model to cite which tool result each claim came from

## Built with

Python · [Ollama](https://ollama.com) · [qwen2.5:7b](https://ollama.com/library/qwen2.5) · [httpx](https://www.python-httpx.org/) · [uv](https://docs.astral.sh/uv/) · Wikipedia API
