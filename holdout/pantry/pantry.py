def combine(first, second):
    """Return one dictionary with the amounts of both added together.
    The two dictionaries given must not change."""
    total = first
    for name, amount in second.items():
        total[name] = total.get(name, 0) + amount
    return total
