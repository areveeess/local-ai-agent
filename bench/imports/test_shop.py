from shop import bill


def test_bill():
    assert bill(["apple", "bread"]) == 75


def test_empty_bill():
    assert bill([]) == 0
