import pytest
import tools

from pathlib import Path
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
        safe_path(str(Path(__file__).resolve()))

def test_write_then_read(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "WORKSPACE", tmp_path)    

    tools.write_file("hello.txt", "hi there")           
    assert tools.read_file("hello.txt") == "hi there"   

def test_append(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "WORKSPACE", tmp_path)
    tools.write_file("hello.txt", "a\n")
    tools.append_file("hello.txt", "b\n")
    assert tools.read_file("hello.txt") == "a\nb\n"

def test_write_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "WORKSPACE", tmp_path)
    tools.write_file("hello.txt", "old")
    tools.write_file("hello.txt", "new")
    assert tools.read_file("hello.txt") == "new"

def test_missing_file_raises_error(tmp_path,monkeypatch):
    monkeypatch.setattr(tools, "WORKSPACE", tmp_path)
    with pytest.raises(FileNotFoundError):
        tools.read_file("hello.txt")

def test_list_files(tmp_path,monkeypatch):
    monkeypatch.setattr(tools, "WORKSPACE", tmp_path)
    tools.write_file("hello.txt", "a\n")
    tools.write_file("hi.txt", "b\n")
    result = tools.list_files()
    assert "hello.txt" in result and "hi.txt" in result

