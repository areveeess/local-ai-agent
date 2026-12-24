from finder import find


def test_middle():
    assert find([1, 4, 9], 4) == 1


def test_every_position():
    numbers = [2, 5, 8, 11, 14]
    assert [find(numbers, n) for n in numbers] == [0, 1, 2, 3, 4]


def test_missing():
    assert find([2, 5, 8], 6) == -1
    assert find([], 1) == -1
