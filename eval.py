import json, os, time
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


def check(reply, expect):
    text = re.sub(r"(?<=\d)[,\s](?=\d{3}(?!\d))", "", reply.lower())
    return all(e.lower() in text for e in expect)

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
            row = {
                "model": label,
                "q": item["q"],
                "reply": reply,
                "used": used,
                "correct": check(reply, item["expect"]),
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

    print("\n| Model | Correct | Used expected tools |")
    print("|---|---|---|")
    for label, *_ in MODELS:
        rows = [r for r in everything if r["model"] == label]
        correct = sum(r["correct"] for r in rows)
        tools_ok = sum(r["right_tools"] for r in rows)
        print(f"| {label} | {correct}/{len(rows)} | {tools_ok}/{len(rows)} |")

if __name__ == "__main__":
    main()