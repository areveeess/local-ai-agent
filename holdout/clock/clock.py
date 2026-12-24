def show(seconds):
    """Return a time like 1:05:09 for hours, minutes and seconds."""
    hours = seconds // 3600
    minutes = seconds // 60
    return f"{hours}:{minutes:02}:{seconds % 60:02}"
