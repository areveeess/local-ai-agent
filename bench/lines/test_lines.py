from lines import find_lines


def test_finds_the_line_number():
    assert find_lines("debug\nport = 1\nend", "port") == [2]