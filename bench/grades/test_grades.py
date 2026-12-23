from grades import report


def test_grades():
    assert report("Asha, 81\nRavi, 49\n") == {"Asha": "B", "Ravi": "F"}


def test_exactly_ninety_is_an_a():
    assert report("Meera, 90") == {"Meera": "A"}


def test_blank_lines_are_skipped():
    assert report("Asha, 50\n\nRavi, 95\n") == {"Asha": "C", "Ravi": "A"}
