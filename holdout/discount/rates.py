RATES = {"student": 20, "senior": 30}


def rate_for(kind):
    """Return the discount for a kind of customer as a percentage, like 20 for 20%."""
    return RATES.get(kind, 0)
