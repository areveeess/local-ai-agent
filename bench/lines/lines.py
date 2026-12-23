def find_lines(text, word):
    """Return the numbers of the lines that contain word, counting from 1."""
    found = []
    for number, line in enumerate(text, start=1):
        if word in line:
            found.append(number)
    return found