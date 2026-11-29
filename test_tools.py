import pytest

from config import WORKSPACE
from tools import add_numbers, safe_path

def test_add_numbers_ints():
    assert add_numbers(2, 3) == 5          


def test_add_numbers_strings():
    assert add_numbers("2", "3") == 5


def test_safe_path_normal_file():
    p = safe_path("notes.txt")                  
    assert p.is_relative_to(WORKSPACE.resolve())


def test_safe_path_tricky_but_safe():
    p = safe_path("../workspace/notes.txt")
    assert p.is_relative_to(WORKSPACE.resolve())


def test_safe_path_blocks_traversal():
    with pytest.raises(ValueError):          
        safe_path("../../passwords.txt")     


def test_safe_path_blocks_absolute():
    with pytest.raises(ValueError):  
        safe_path("C:/Windows/win.ini")