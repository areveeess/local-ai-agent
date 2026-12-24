from podium import podium


def test_best_first():
    assert podium({"Asha": 5, "Ravi": 9, "Meera": 7}) == ["Ravi", "Meera", "Asha"]


def test_equal_scores_are_alphabetical():
    assert podium({"Ravi": 7, "Asha": 7, "Meera": 9}) == ["Meera", "Asha", "Ravi"]


def test_only_the_top_places():
    assert podium({"a": 1, "b": 2, "c": 3}, places=2) == ["c", "b"]
