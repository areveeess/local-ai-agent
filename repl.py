import importlib
import os
import ast
import io
import traceback
from contextlib import redirect_stdout
import sys
import json

def run_code(code: str, namespace: dict) -> dict:
    buffer = io.StringIO()          
    error = None                    

    with redirect_stdout(buffer):   
        try:
            tree = ast.parse(code, filename="<code>")
            last = None
            if tree.body and isinstance(tree.body[-1], ast.Expr):
                last=tree.body.pop()

            exec(compile(tree, "<code>", "exec"), namespace)

            if last is not None:
                value = eval(compile(ast.Expression(last.value), "<code>", "eval"), namespace)
                if value is not None:
                    print(repr(value))
        except SyntaxError as e:
            error = "".join(traceback.format_exception_only(e))
        except Exception as e:
            error = "".join(traceback.format_exception(type(e),e, e.__traceback__.tb_next))

    return {"output": buffer.getvalue(), "error": error}

sys.path[0] = os.getcwd() 
namespace = {}

for line in sys.stdin:
    try:
        requests = json.loads(line)
        importlib.invalidate_caches()
        reply = run_code(requests["code"], namespace)
    except Exception as e:
        print(json.dumps({"output":"", "error":f"invalid request: {e}"}), flush=True)
        continue
    print(json.dumps(reply), flush=True)