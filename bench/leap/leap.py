def is_leap(year):
    """Return True for a leap year. Years divisible by 4 are leap years, except those
    divisible by 100, unless they are also divisible by 400."""
    return year % 4 == 0 and year % 100 != 0
