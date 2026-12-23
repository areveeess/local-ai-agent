from reader import read_marks


def grade(mark):
    """90 and above is A, 75 and above is B, 50 and above is C, and anything lower is F."""
    if mark > 90:
        return "A"
    if mark >= 75:
        return "B"
    if mark >= 50:
        return "C"
    return "F"


def report(text):
    """Return a dictionary of names and grades."""
    return {name: grade(mark) for name, mark in read_marks(text).items()}
