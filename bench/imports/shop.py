from bench.imports.prices import PRICES


def bill(items):
    """Return the total price of a list of item names."""
    return sum(PRICES[item] for item in items)
