from booking import can_book


def test_clash():
    assert not can_book(10, 12, [(11, 13)])
    assert not can_book(10, 14, [(11, 12)])


def test_back_to_back_is_allowed():
    assert can_book(12, 13, [(10, 12), (13, 15)])


def test_empty_room():
    assert can_book(9, 10, [])
