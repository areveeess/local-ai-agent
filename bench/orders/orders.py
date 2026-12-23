from money import percent_of


def order_total(prices, tax_percent):
    """Return the total of the prices with tax added. All amounts are in whole paise."""
    subtotal = sum(prices)
    return subtotal + percent_of(subtotal, tax_percent)
