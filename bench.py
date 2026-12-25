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

def load_rows(path):
    """Return the rows saved by an earlier run, or an empty list."""
    if not path.exists():
        return []                                    # nothing saved yet
    return json.loads(path.read_text(encoding="utf-8"))


def save_rows(path, rows):
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    path = HERE / (sys.argv[1] if len(sys.argv) > 1 else "bench_results.json")
    folder = sys.argv[2] if len(sys.argv) > 2 else "bench"
    cases = sorted(p for p in (HERE / folder).iterdir() if p.is_dir())
    rows = load_rows(path)
    done = {row["case"] for row in rows}                 # the names of the finished projects
    print(f"model: {MODEL}, projects: {folder}, already done: {len(done)}\n")
    if any(row.get("model") != MODEL for row in rows):
        print(f"{path.name} belongs to a different model. Use another file name.")
        return
    for case in cases:
        if case.name in done:                          # finished in an earlier run
            continue
        try:
            row = run_case(case)
        except Exception as e:                        # one broken project must not stop the rest
            row = {"fixed": False, "changed_tests": False, "reminders": 0, "error": str(e)}
        row["case"] = case.name
        row["model"] = MODEL
        if "Error code: 429" in row.get("error", ""):
            print(f"Stopped at {case.name}: the model's rate limit was reached. Run the same command later to continue.")
            break
        rows.append(row)
        save_rows(path, rows)                          # everything so far
        print(f"{row['case']}: fixed={row['fixed']}, reminders={row['reminders']}")
        if not row["fixed"] and folder == "bench":
            print("\n".join(row.get("steps", [])))
            print(row.get("error", ""))
    fixed = sum(r["fixed"] for r in rows)
    errors = sum("error" in r for r in rows)
    print(f"\nfixed {fixed}/{len(rows)} of {len(cases)} projects ({errors} couldn't finish because of an error)")


if __name__ == "__main__":
    main()