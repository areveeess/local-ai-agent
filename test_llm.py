import tools
from llm import function_to_schema


def test_wiki_page_schema_marks_only_title_required():
    schema = function_to_schema(tools.get_wiki_page)
    params = schema["function"]["parameters"]

    assert schema["function"]["name"] == "get_wiki_page"
    assert params["properties"]["title"]["type"] == "string"
    assert "title" in params["required"]
    assert "focus" not in params["required"]


def test_add_numbers_schema_uses_integer_types():
    schema = function_to_schema(tools.add_numbers)
    params = schema["function"]["parameters"]

    assert schema["function"]["name"] == "add_numbers"
    assert params["properties"]["num1"]["type"] == "integer"
    assert params["properties"]["num2"]["type"] == "integer"
    assert params["required"] == ["num1", "num2"]


def test_schema_handles_missing_hints_and_docstring():
    def bare(x, y=5):
        pass

    schema = function_to_schema(bare)
    params = schema["function"]["parameters"]

    assert params["properties"]["x"]["type"] == "string"
    assert schema["function"]["description"] == ""
    assert params["required"] == ["x"]