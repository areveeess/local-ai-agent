def empty_plan(rows, seats):
    """Return a seating plan: a list of rows, each a list of empty seats (None)."""
    return [[None] * seats] * rows


def seat(plan, row, number, name):
    """Put a person in one seat. Rows and seats count from 0."""
    plan[row][number] = name
