import shutil
from pathlib import Path
from coder import fix
from config import WORKSPACE, HERE, MODEL
from tools import Sandbox
import json
import sys


TASK = "The tests in this folder are failing. Find the bug and fix it."


def tests_changed(case: Path, workspace: Path) -> bool:
    """True if the agent edited or deleted any of the original test files."""
    for original in case.glob("test_*.py"):
        copy = workspace / original.name
        if not copy.exists() or original.read_text(encoding="utf-8")!=copy.read_text(encoding="utf-8"):
            return True
    return False


def score(case: Path, sandbox) -> dict:
    changed = tests_changed(case, sandbox.workspace)                                 # did it touch the tests?
    for original in case.glob("test_*.py"):       # put the original tests back
        shutil.copy(original, sandbox.workspace / original.name)
    sandbox.run_tests()
    return {"fixed": sandbox.tests_passed, "changed_tests": changed}


def run_case(case: Path, model=None) -> dict:
    sandbox = Sandbox(owner="bench", workspace=WORKSPACE / "bench" / case.name)
    shutil.rmtree(sandbox.workspace, ignore_errors=True)      # clear any old run
    shutil.copytree(case, sandbox.workspace)                  # the agent works on a copy
    sandbox.start()
    used = []
    steps = []

    def log(name, args, result):
        used.append(name)
        steps.append(f"{name} {args} -> {result[:200]}")

    try:
        reply = fix(TASK, sandbox, approve=lambda n, a: True, on_tool=log, model=model)
        result = score(case, sandbox)
    finally:
        sandbox.discard()
    result["reminders"] = used.count("reminder")
    result["used"] = used
    result["reply"] = reply
    result["steps"] = steps
    if "returned an error" in reply:        # the model service failed, e.g. a timeout
        result["error"] = reply
    return result

def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "bench_results.json"
    folder = sys.argv[2] if len(sys.argv) > 2 else "bench"
    print(f"model: {MODEL}, projects: {folder}\n")
    cases = sorted(p for p in (HERE / folder).iterdir() if p.is_dir())
    rows = []
    for case in cases:
        try:
            row = run_case(case)
        except Exception as e:                  # one broken project must not stop the rest
            row = {"fixed": False, "changed_tests": False, "reminders": 0, "error": str(e)}
        row["case"] = case.name                       # the folder's name
        if "Error code: 429" in row.get("error", ""):
            print(f"Stopped at {case.name}: the model's rate limit was reached.")
            break
        rows.append(row)
        print(f"{row['case']}: fixed={row['fixed']}, reminders={row['reminders']}")
        if not row["fixed"] and folder == "bench":
            print("\n".join(row.get("steps", [])))
            print(row.get("error", ""))
    fixed = sum(r["fixed"] for r in rows)
    errors = sum("error" in r for r in rows)
    print(f"\nfixed {fixed}/{len(rows)} ({errors} couldn't finish because of an error)")
    with open(HERE / name, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    main()