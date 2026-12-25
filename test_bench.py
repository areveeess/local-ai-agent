from bench import score
import bench
from test_coder import FakeSandbox
from tools import write_text


def test_score_catches_changed_tests(tmp_path):
    case, work = tmp_path / "case", tmp_path / "work"
    write_text(case, "test_cart.py", "original")
    write_text(work, "test_cart.py", "cheated")
    write_text(work, "cart.py", "fixed")
    assert score(case, FakeSandbox(work)) == {"fixed": True, "changed_tests": True}
    assert (work / "test_cart.py").read_text() == "original"

def test_benchmark_continues_after_a_rate_limit(tmp_path, monkeypatch):
    for name in ("a", "b", "c"):
        (tmp_path / "projects" / name).mkdir(parents=True)
    ran = []
    limited = {"b"}

    def fake_run(case):
        ran.append(case.name)
        row = {"fixed": True, "changed_tests": False, "reminders": 0}
        if case.name in limited:
            row["error"] = "Error code: 429 - Rate limit reached"
        return row

    monkeypatch.setattr(bench, "HERE", tmp_path)
    monkeypatch.setattr(bench, "run_case", fake_run)
    monkeypatch.setattr("sys.argv", ["bench.py", "results.json", "projects"])

    bench.main()                        # stops at b
    assert ran == ["a", "b"]
    limited.clear()                     # the limit has refilled
    bench.main()                        # continues with b, and doesn't repeat a
    assert ran == ["a", "b", "b", "c"]
    assert [row["case"] for row in bench.load_rows(tmp_path / "results.json")] == ["a", "b", "c"]