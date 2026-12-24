from pantry import combine


def test_adds_amounts():
    assert combine({"rice": 2}, {"rice": 1, "oil": 3}) == {"rice": 3, "oil": 3}


def test_leaves_the_originals_alone():
    home, shop = {"rice": 2}, {"rice": 1}
    combine(home, shop)
    assert home == {"rice": 2}
    assert shop == {"rice": 1}
