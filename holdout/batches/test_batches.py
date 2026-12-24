from batches import batches


def test_even_split():
    assert batches([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]


def test_shorter_last_batch():
    assert batches([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]


def test_nothing_to_split():
    assert batches([], 3) == []
