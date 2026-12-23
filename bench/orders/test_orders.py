from orders import order_total


def test_no_tax():
    assert order_total([1000, 500], 0) == 1500


def test_tax_is_added():
    assert order_total([1000, 1000], 18) == 2360


def test_tax_is_rounded_to_whole_paise():
    total = order_total([333], 5)
    assert total == 350
    assert isinstance(total, int)
