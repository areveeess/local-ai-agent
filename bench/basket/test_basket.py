from basket import add_item


def test_adds_to_a_given_basket():
    assert add_item("tea", ["milk"]) == ["milk", "tea"]


def test_each_new_basket_starts_empty():
    assert add_item("tea") == ["tea"]
    assert add_item("milk") == ["milk"]
