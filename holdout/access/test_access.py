from access import can_enter


def test_first_guest():
    assert can_enter("asha", ["Asha", "Ravi"])


def test_later_guest():
    assert can_enter("Meera", ["Asha", "Ravi", "meera"])


def test_not_invited():
    assert not can_enter("Tom", ["Asha", "Ravi"])
    assert not can_enter("Tom", [])
