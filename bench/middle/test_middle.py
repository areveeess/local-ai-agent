from middle import median


def test_odd_count():
    assert median([5, 1, 3]) == 3


def test_even_count():
    assert median([4, 1, 3, 2]) == 2.5


def test_does_not_change_the_list():
    numbers = [3, 1, 2]
    median(numbers)
    assert numbers == [3, 1, 2]
