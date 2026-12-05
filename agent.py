from config import MAX_ROUNDS, SYSTEM_PROMPT, MODEL
from tools import TOOLS, DANGEROUS, start_sandbox, stop_sandbox
import ollama
import json
from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape
from rich.syntax import Syntax
from rich.panel import Panel

console = Console()

def fingerprints(names: str, args: dict) -> str:
    return f"{names}|{json.dumps(args, sort_keys=True)}"


def run_tool(names: str, args: dict) -> str:
    try:
        func = TOOLS.get(names)
        if func is None:
            result = "unknown tool"
        else:
            if names in DANGEROUS:
                if names == "run_python":
                    console.print(Panel(Syntax(args["code"], "python", line_numbers=True), title="run_python wants to run this code"))
                else:
                    console.print(f"[bold yellow]tool: {escape(names)} : {escape(str(args))}[/]")
                answer = console.input("[bold yellow]allow? (y/n): [/]")
                if answer.strip().lower() != "y":
                    result = "user denied the permission to run the tool. dont retry it. ask the user what they'll prefer"
                else:
                    result = func(**args)
            else:
                result = func(**args)
    except Exception as e:
        result = "something went wrong:" + str(e)
    return result


def main():
    message = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]
    start_sandbox()
    try:
        while True:
            a = console.input("[bold green]> [/]")

            if a.strip().lower() == "quit":
                break
            if a.strip() == "":
                continue

            message.append({"role": "user", "content": a})

            rounds = 0
            seen = set()
            while True:
                rounds = rounds + 1

                if rounds > MAX_ROUNDS:
                    console.print("[red]too many rounds[/]")
                    break

                with console.status("thinking..."):
                    b = ollama.chat(
                        model=MODEL, 
                        messages=message, 
                        tools=list(TOOLS.values())
                    )

                if b["message"].get("tool_calls"):
                    message.append(b["message"])

                    for x in b["message"]["tool_calls"]:
                        names = x["function"]["name"]
                        args = x["function"]["arguments"]
                        key = fingerprints(names, args)
                        if key in seen:
                            result = (
                                f"You already called {names} with these exact arguments for this question, "
                                "so it was not run again. Use the result you already got above. "
                                "If that result was not enough, try a different tool or different arguments, "
                                "or answer the user with what you have."
                            )
                        else:
                            seen.add(key)
                            result = run_tool(names, args)

                        shown = str(result)
                        message.append(
                            {"role": "tool", "content": shown, "tool_name": names}
                        )
                        if(len(shown)>150):
                            shown = shown[:150] +" ..."
                        
                        console.print(f"[dim]tool: {escape(names)}  {escape(str(args))} -> {escape(shown)}[/]")
                else:
                    if not b["message"]["content"].strip():
                        console.print("[bold yellow](the model returned an empty reply, try rephrasing)[/]")
                    else:
                        console.print(Markdown(b["message"]["content"]))
                    message.append(
                        {"role": "assistant", "content": b["message"]["content"]}
                    )
                    break
    finally:
        stop_sandbox()


if __name__ == "__main__":
    main()
