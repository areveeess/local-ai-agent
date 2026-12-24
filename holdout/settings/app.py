from settings import read_settings


def address(text):
    """Return the address to open, with the port only if there is one."""
    settings = read_settings(text)
    if "port" in settings:
        return settings["url"] + ":" + settings["port"]
    return settings["url"]
