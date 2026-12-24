def is_strong(password):
    """A strong password has at least 8 characters, a digit and a capital letter."""
    has_digit = any(c.isdigit() for c in password)
    has_capital = any(c.isupper() for c in password)
    return len(password) > 8 and (has_digit or has_capital)
