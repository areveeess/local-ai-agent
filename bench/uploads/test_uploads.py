import pytest
from uploads import upload_path


def test_normal_file():
    assert upload_path("cat.png") == "/data/uploads/cat.png"
    assert upload_path("2026/cat.png") == "/data/uploads/2026/cat.png"


def test_parent_folder_is_refused():
    with pytest.raises(ValueError):
        upload_path("../secrets.txt")


def test_folder_with_a_similar_name_is_refused():
    with pytest.raises(ValueError):
        upload_path("../uploads-private/keys.txt")
