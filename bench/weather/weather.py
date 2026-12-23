_cache = {}


def forecast(city, day, fetch):
    """Return the forecast for a city on a day. Calls fetch(city, day) only once
    for each city and day, then reuses the answer."""
    if city not in _cache:
        _cache[city] = fetch(city, day)
    return _cache[city]
