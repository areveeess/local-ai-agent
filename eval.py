import json, os, shutil, time
from openai import OpenAI
import agent
from agent import agent_turn
from tools import make_tools, Sandbox
from config import SYSTEM_PROMPT, WORKSPACE, HERE
import re

GROQ = "https://api.groq.com/openai/v1"
GROQ_KEY = os.getenv("LLM_API_KEY")

MODELS = [
    ("qwen2.5:7b (local)", "http://localhost:11434/v1", "ollama", "qwen2.5:7b"),
    ("qwen3.8-27b (Groq)", GROQ, GROQ_KEY, "qwen/qwen3.8-27b"),
    ("gpt-oss-20b (Groq)", GROQ, GROQ_KEY, "openai/gpt-oss-20b"),
]


def clean(text):
    """Lower-case the text, drop Markdown marks, and turn 6,912 or 6 912 into 6912."""
    text = text.lower().replace("’", "'").replace("*", "").replace("`", "")
    return re.sub(r"(?<=\d)[,\s](?=\d{3}(?!\d))", "", text)


def contains(text, phrase):
    """True if phrase is in text as a whole word or number, so "36" doesn't match "1936"."""
    return re.search(r"(?<!\w)" + re.escape(clean(phrase)) + r"(?!\w)", text) is not None


def check(reply, item):
    text = clean(reply)
    for wanted in item["expect"]:
        options = [wanted] if isinstance(wanted, str) else wanted      # a list means "any of these"
        if not any(contains(text, option) for option in options):
            return False
    return not any(contains(text, bad) for bad in item.get("reject", []))


def reset_workspace(workspace, setup):
    """Empty the workspace, then write the files this question needs."""
    for path in workspace.iterdir():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    for name, content in setup.items():
        (workspace / name).write_text(content, encoding="utf-8")


def files_ok(workspace, expected):
    """Compare files with what they should contain now. None means the file must not exist."""
    for name, content in expected.items():
        path = workspace / name
        if content is None:
            if path.exists():
                return False
        elif not path.exists() or path.read_text(encoding="utf-8").strip() != content.strip():
            return False
    return True


def rate_limited(reply):
    return "Error code: 429" in reply


def run_model(label, base_url, api_key, model, questions, pause=0):
    agent.client = OpenAI(base_url=base_url, api_key=api_key)
    agent.MODEL = model
    sandbox = Sandbox(owner="eval", workspace=WORKSPACE / "eval")
    sandbox.start()
    tools = make_tools(sandbox)
    results = []
    try:
        for i, item in enumerate(questions, 1):
            used = []
            reset_workspace(sandbox.workspace, item.get("setup", {}))
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]   # fresh conversation per question
            start = time.perf_counter()
            try:
                reply = agent_turn(messages, item["q"], tools,
                                   approve=lambda n, a: True,
                                   on_tool=lambda n, a, r: used.append(n))
            except Exception as e:                  # one broken question must not stop the whole run
                reply = f"(crashed: {e})"
            seconds = time.perf_counter() - start
            if rate_limited(reply):
                print("  rate limited: stopping here, run again later to resume")
                break
            state_ok = files_ok(sandbox.workspace, item.get("files_after", {}))
            row = {
                "model": label,
                "q": item["q"],
                "reply": reply,
                "used": used,
                "files_ok": state_ok,
                "correct": check(reply, item) and state_ok,
                "right_tools": all(t in used for t in item["tools"]),
                "seconds": round(seconds, 1),
            }
            results.append(row)
            mark = "✓" if row["correct"] else "✗"
            print(f"  [{i}/{len(questions)}] {mark} {row['seconds']}s  {item['q'][:60]}")
            time.sleep(pause)
    finally:
        sandbox.discard()
    return results


def main():
    with open(HERE / "questions.json", encoding="utf-8") as f:
        questions = json.load(f)

    path = HERE / "results.json"
    everything = []
    if path.exists():                           # keep finished answers, drop rate-limited ones
        with open(path, encoding="utf-8") as f:
            everything = [r for r in json.load(f) if not rate_limited(r["reply"])]

    by_text = {item["q"]: item for item in questions}
    everything = [r for r in everything if r["q"] in by_text]
    for r in everything:                        # score saved answers again, in case the checks changed
        r["correct"] = check(r["reply"], by_text[r["q"]]) and r.get("files_ok", True)

    for label, base_url, api_key, model in MODELS:
        done = {r["q"] for r in everything if r["model"] == label}
        todo = [item for item in questions if item["q"] not in done]
        print(f"\n== {label}: {len(todo)} to run ==")
        if not todo:
            continue
        pause = 2 if base_url == GROQ else 0
        everything += run_model(label, base_url, api_key, model, todo, pause)
        with open(path, "w", encoding="utf-8") as f:       # save after every model
            json.dump(everything, f, indent=2, ensure_ascii=False)

    categories = list(dict.fromkeys(item["category"] for item in questions))
    print("\n| Model | " + " | ".join(categories) + " | Used expected tools |")
    print("|---" * (len(categories) + 2) + "|")
    for label, *_ in MODELS:
        rows = [r for r in everything if r["model"] == label]
        cells = []
        for category in categories:
            scored = [r for r in rows if by_text[r["q"]]["category"] == category]
            cells.append(f"{sum(r['correct'] for r in scored)}/{len(scored)}")
        cells.append(f"{sum(r['right_tools'] for r in rows)}/{len(rows)}")
        print(f"| {label} | " + " | ".join(cells) + " |")

    print("\nWrong answers (read these before trusting the scores):")
    for r in everything:
        if not r["correct"]:
            print(f"\n- {r['model']}: {r['q'][:80]}")
            print(f"  files ok: {r.get('files_ok', True)}, tools: {r['used']}")
            print(f"  {r['reply'][:300]}")


if __name__ == "__main__":
    main()