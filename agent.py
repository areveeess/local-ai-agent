from config import MAX_ROUNDS, SYSTEM_PROMPT, MODEL, WORKSPACE
from tools import make_tools, DANGEROUS, Sandbox
from llm import client, function_to_schema
import json
from rich.console import Console
from openai import APIError, BadRequestError
from rich.markdown import Markdown
from rich.markup import escape
from rich.syntax import Syntax
from rich.panel import Panel


console = Console()
DENIED = (
    "The user chose not to allow this, so it was not run. Don't retry it. "
    "Tell the user you didn't run it because they declined, "
    "then ask what they'd like to do instead."
)
READ_FIRST = "You haven't read"

CHANGES_FILES = {"write_file", "append_file", "edit_file", "run_python"}
REPAIRABLE = ("tool call validation failed", "failed to parse tool call arguments")


def fingerprints(names: str, args: dict) -> str:
    return f"{names}|{json.dumps(args, sort_keys=True)}"


def run_tool(names: str, args: dict, tools: dict, approve) -> str:
    try:
        func = tools.get(names)
        if func is None:
            return "unknown tool"

        if names in DANGEROUS and not approve(names, args):
            return DENIED

        return str(func(**args))
    except Exception as e:
        return "something went wrong: " + str(e)


def agent_turn(message: list, user_text: str, tools: dict, approve, on_tool, model: str | None = None,
               unfinished=None, max_rounds: int | None = None) -> str:
    """Run the model and tools for ONE user message. Returns the final reply text."""
    model = model or MODEL
    message.append({"role": "user", "content": user_text})

    max_rounds = max_rounds or MAX_ROUNDS
    rounds = 0
    reminders = 0
    seen = set()
    repaired = False
    schemas = [function_to_schema(f) for f in tools.values()]
    while True:
        rounds = rounds + 1
        if rounds > max_rounds:
            return "(stopped: too many rounds)"

        try:
            response = client.chat.completions.create(
                model=model, messages=message, tools=schemas, temperature=0
            )
        except BadRequestError as e:
            if any(p in str(e).lower() for p in REPAIRABLE) and not repaired:
                repaired = True
                on_tool("rejected tool call", {}, e.message)
                message.append({
                    "role": "user",
                    "content": (
                        f"Your last tool call was rejected before it ran: {e.message} "
                        f"The only tools that exist are: {', '.join(tools)}. "
                        "Call one of them again with valid JSON and every required argument."
                    ),
                })
                continue
            return f"the model service ({model}) returned an error: {e}"
        except APIError as e:
            return f"the model service ({model}) returned an error: {e}"
        msg = response.choices[0].message

        if msg.tool_calls:
            message.append(msg.model_dump(exclude_none=True))
            for x in msg.tool_calls:
                names = x.function.name
                try:
                    args = json.loads(x.function.arguments or "{}")
                except json.JSONDecodeError:
                    result = "Your arguments were not valid JSON. Call the tool again with valid JSON arguments."
                    message.append({"role": "tool", "content": result, "tool_call_id": x.id})
                    on_tool(names, {}, result)
                    continue 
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
                    result = run_tool(names, args, tools, approve)
                    if names in CHANGES_FILES and result != DENIED:
                        seen = {key}
                    if result.startswith(READ_FIRST):
                        seen.discard(key)      # the same edit may be right, now it has seen the file

                message.append({"role": "tool", "content": result, "tool_call_id": x.id})
                on_tool(names, args, result)
        else:
            content = msg.content or ""
            message.append({"role": "assistant", "content": content})
            reason = unfinished(content) if unfinished and reminders < 3 else None
            if reason:
                reminders = reminders + 1
                message.append({"role": "user", "content": reason})
                on_tool("reminder", {"said":content}, reason)
                seen = set()
                continue
            if not content.strip():
                return "(the model returned an empty reply, try rephrasing)"
            return content


def main():
    from coder import fix          # imported here because coder.py imports this file
    sandbox = Sandbox(workspace=WORKSPACE / "cli")
    tools = make_tools(sandbox)
    message = [{"role": "system", "content": SYSTEM_PROMPT}]
    status = console.status("thinking...")

    def terminal_approve(name, args) -> bool:
        status.stop()
        if name == "run_python":
            console.print(
                Panel(
                    Syntax(args["code"], "python", line_numbers=True),
                    title="run_python wants to run this code",
                )
            )
        elif name == "edit_file":
            diff = "\n".join(
                ["- " + line for line in args.get("old", "").split("\n")]
                + ["+ " + line for line in args.get("new", "").split("\n")]
            )
            console.print(Panel(Syntax(diff, "diff"), title=f"edit_file wants to change {escape(str(args.get('path')))}"))
        else:
            console.print(f"[bold yellow]tool: {escape(name)} : {escape(str(args))}[/]")
        answer = console.input("[bold yellow]allow? (y/n): [/]")
        status.start()
        return answer.strip().lower() == "y"

    def terminal_log(name, args, result):
        shown = str(result)
        if len(shown) > 150:
            shown = shown[:150] + " ..."
        console.print(
            f"[dim]tool: {escape(name)}  {escape(str(args))} -> {escape(shown)}[/]"
        )

    console.print(f"[dim]model: {escape(MODEL)}[/]")
    sandbox.start()
    try:
        while True:
            a = console.input("[bold green]> [/]")
            if a.strip().lower() == "quit":
                break
            if a.strip() == "":
                continue

            status.start()
            try:
                if a.startswith("/fix "):
                    reply = fix(a[5:], sandbox, terminal_approve, terminal_log)
                else:
                    reply = agent_turn(message, a, tools, terminal_approve, terminal_log)
            finally:
                status.stop()
            console.print(Markdown(reply))
    finally:
        sandbox.stop()


if __name__ == "__main__":
    main()