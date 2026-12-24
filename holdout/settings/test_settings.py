from app import address
from settings import read_settings


def test_comments_and_blank_lines():
    assert read_settings("# my app\n\nname = demo\n") == {"name": "demo"}


def test_port():
    assert address("url = example.com\nport = 80") == "example.com:80"


def test_value_with_equals_signs():
    assert address("url = example.com/?page=2&sort=new") == "example.com/?page=2&sort=new"
