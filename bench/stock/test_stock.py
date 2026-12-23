from stock import remove_sold_out


def test_one_sold_out():
    items = [("pen", 3), ("cup", 0), ("bag", 1)]
    remove_sold_out(items)
    assert items == [("pen", 3), ("bag", 1)]


def test_two_in_a_row():
    items = [("pen", 0), ("cup", 0), ("bag", 1)]
    remove_sold_out(items)
    assert items == [("bag", 1)]
