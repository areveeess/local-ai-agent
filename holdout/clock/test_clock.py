from clock import show


def test_under_an_hour():
    assert show(65) == "0:01:05"


def test_over_an_hour():
    assert show(3909) == "1:05:09"
    assert show(7200) == "2:00:00"
