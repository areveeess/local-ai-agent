from password import is_strong


def test_strong():
    assert is_strong("Mountain42")


def test_exactly_eight_characters():
    assert is_strong("Monsoon7")


def test_needs_a_digit_and_a_capital():
    assert not is_strong("mountain42")
    assert not is_strong("Mountains")


def test_too_short():
    assert not is_strong("Rain7")
