import posixpath

ROOT = "/data/uploads"


def upload_path(name):
    """Return the full path for an uploaded file inside ROOT.
    Raise ValueError if the name would lead anywhere outside ROOT."""
    path = posixpath.normpath(posixpath.join(ROOT, name))
    if not path.startswith(ROOT):
        raise ValueError("outside the uploads folder")
    return path
