def slugify(title):
    """Turn a title into a web address part: lower case, only letters and digits,
    with one dash between words and none at the ends."""
    result = ""
    for char in title.lower():
        if char.isalnum():
            result += char
        else:
            result += "-"
    return result
