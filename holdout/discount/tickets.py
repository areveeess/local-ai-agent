from rates import rate_for


def ticket_price(price, kind):
    """Return the price after the customer's discount."""
    return price * (1 - rate_for(kind))
