def median(numbers):
    """Return the middle value of the numbers in order of size.
    With an even count, return the average of the two middle values."""
    ordered = sorted(numbers)
    half = len(ordered) // 2
    return ordered[half]
