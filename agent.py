from config import MAX_ROUNDS, SYSTEM_PROMPT, MODEL
from tools import TOOLS, DANGEROUS
import ollama
import json


def fingerprints(names: str, args: dict) -> str:
    return f"{names}|{json.dumps(args, sort_keys=True)}"


def run_tool(names: str, args: dict) -> str:
    try:
        func = TOOLS.get(names)
        if func is None:
            result = "unknown tool"
        else:
            if names in DANGEROUS:
                print(f"tool: {names} : {args}")
                answer = input("allow? (y/n)")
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

    while True:
        a = input(">")

        if a == "quit" or "QUIT" or "Quit":
            break
        if a.strip() == "":
            continue

        message.append({"role": "user", "content": a})

        rounds = 0
        seen = set()
        while True:
            rounds = rounds + 1

            if rounds > MAX_ROUNDS:
                print("too many rounds")
                break

            b = ollama.chat(model=MODEL, messages=message, tools=list(TOOLS.values()))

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

                    message.append(
                        {"role": "tool", "content": str(result), "tool_name": names}
                    )

                    print(f"tool: {names}  {args} -> {result}")
            else:
                print(b["message"]["content"])
                message.append(
                    {"role": "assistant", "content": b["message"]["content"]}
                )
                break


if __name__ == "__main__":
    main()
