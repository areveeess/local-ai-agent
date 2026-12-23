def read_marks(text):
    """Read lines like "Asha, 81" into a dictionary of names and whole-number marks.
    Blank lines are skipped."""
    marks = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        name, mark = line.split(",")
        marks[name] = mark.strip()
    return marks
