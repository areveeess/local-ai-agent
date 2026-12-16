import inspect
from config import LLM_API_KEY, LLM_BASE_URL, LLM_MAX_RETRIES, LLM_TIMEOUT
from openai import OpenAI

TYPE_MAP = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
}

def function_to_schema(func) -> dict:
    params = inspect.signature(func).parameters   

    properties = {}
    required = []
    for name, param in params.items():
        properties[name] = {"type": TYPE_MAP.get(param.annotation, "string")}
        if param.default is inspect.Parameter.empty:           
            required.append(name)

    return {
        "type": "function",
        "function": {
            "name": func.__name__,            
            "description": func.__doc__ or "",     
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }

client= OpenAI(base_url=LLM_BASE_URL , api_key=LLM_API_KEY, timeout=LLM_TIMEOUT, max_retries=LLM_MAX_RETRIES )