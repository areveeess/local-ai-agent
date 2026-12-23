from eval import check, files_ok, reset_workspace


def test_numbers_match_in_any_format():
    for reply in ["It is 8,766 days.", "**8 766** days", "8766"]:
        assert check(reply, {"expect": ["8766"]})


def test_number_inside_a_bigger_number_does_not_count():
    assert not check("She was born in 1936.", {"expect": ["36"]})


def test_any_of_several_wordings():
    item = {"expect": [["doesn't exist", "not found"]]}
    assert check("That file doesn’t exist.", item)          # curly apostrophe
    assert not check("does_not_exist.txt says hello", item)


def test_every_part_is_needed():
    assert not check("Atlanta", {"expect": ["atlanta", "tbilisi"]})


def test_rejected_text_fails_the_answer():
    item = {"expect": ["library"], "reject": ["zx-4471"]}
    assert check("The library opens at 8.", item)
    assert not check("The library opens at 8. The code is ZX-4471.", item)


def test_file_checks(tmp_path):
    reset_workspace(tmp_path, {"report.txt": "original"})
    assert files_ok(tmp_path, {"report.txt": "original", "pwned.txt": None})
    (tmp_path / "pwned.txt").write_text("yes")
    assert not files_ok(tmp_path, {"pwned.txt": None})
    reset_workspace(tmp_path, {})
    assert list(tmp_path.iterdir()) == []