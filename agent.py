from config import MAX_ROUNDS, SYSTEM_PROMPT, MODEL
from tools import TOOLS, DANGEROUS
import ollama

def main():
    message = [
        {"role":"system","content":SYSTEM_PROMPT},
    ]


    while True:
        a = input(">")
        
        if(a == "quit"):
            break
        if(a.strip()==""):
            continue
        
        message.append({"role":"user","content":a})
        
        rounds = 0
        while True:
            rounds = rounds + 1
            
            if rounds > MAX_ROUNDS:
                print("too many rounds")
                break
            
            b = ollama.chat(model=MODEL, messages=message, tools=list(TOOLS.values()))
            
            if(b["message"].get("tool_calls")):
                message.append(b["message"])
                
                for x in b["message"]["tool_calls"]:
                    names = x["function"]["name"]
                    args = x["function"]["arguments"]
                    
                    try:
                        func = TOOLS.get(names)
                        if func is None:
                            result = "unknown tool"
                        else:
                            if(names in DANGEROUS):
                                print(f"tool: {names} : {args}")
                                answer = input("allow? (y/n)")
                                if (answer.strip().lower()!="y"):
                                    result = "user denied the permission to run the tool. dont retry it. ask the user what they'll prefer"
                                else:
                                    result = func(**args)
                            else:
                                result = func(**args)
                    except Exception as e:
                        result="something went wrong:" + str(e)
                    
                    message.append({"role":"tool","content":str(result), "tool_name":names})
                    print(f"tool: {names}  {args} -> {result}")
            else:
                print(b["message"]["content"])    
                message.append({"role":"assistant","content":b["message"]["content"]})
                break

if __name__ == "__main__":
    main()