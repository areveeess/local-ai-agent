from slug import slugify


def test_simple_title():
    assert slugify("Hello World") == "hello-world"


def test_several_symbols_become_one_dash():
    assert slugify("Tea & Coffee") == "tea-coffee"


def test_no_dash_at_the_ends():
    assert slugify("  What now?  ") == "what-now"
