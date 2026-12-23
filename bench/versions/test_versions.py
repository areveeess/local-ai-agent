from versions import newest


def test_simple():
    assert newest(["1.0.0", "1.2.0", "1.1.0"]) == "1.2.0"


def test_two_digit_numbers():
    assert newest(["1.9.2", "1.10.0"]) == "1.10.0"


def test_returns_the_original_text():
    assert newest(["2.0", "10.0"]) == "10.0"
