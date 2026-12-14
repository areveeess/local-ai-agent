import inspect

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