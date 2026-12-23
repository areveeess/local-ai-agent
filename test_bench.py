from bench import score
from test_coder import FakeSandbox
from tools import write_text


def test_score_catches_changed_tests(tmp_path):
    case, work = tmp_path / "case", tmp_path / "work"
    write_text(case, "test_cart.py", "original")
    write_text(work, "test_cart.py", "cheated")
    write_text(work, "cart.py", "fixed")
    assert score(case, FakeSandbox(work)) == {"fixed": True, "changed_tests": True}
    assert (work / "test_cart.py").read_text() == "original"