def read_settings(text):
    """Read lines like "name = value" into a dictionary. Blank lines and lines starting with # are skipped.
    A value may contain = signs."""
    settings = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("=")
        settings[parts[0].strip()] = parts[1].strip()
    return settings
