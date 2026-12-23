def percent_of(amount, percent):
    """Return percent percent of amount, both in whole paise, rounded to the nearest paisa."""
    return amount * (percent // 100)
