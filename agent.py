from pathlib import Path
from datetime import datetime
import ollama
import httpx

HERE = Path(__file__).parent
WORKSPACE = (HERE)/"workspace"

message = [
    {"role":"system","content":"You are a helpful assistant, which only uses tools whenever they help answer the question, without asking first.. You must reply normally for casual chats. Dont hallucinate tools. When you use a search tool, answer only from what the tool returned. If the result doesn't contain the answer, say you couldn't find it. Don't guess."},
]

def search_wiki(topic:str)->str:
    """searches for facts about peoples, places, or things using wikipedia page title search which should be name rather an entire question"""
    topic = topic.replace(" ", "_")
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{topic}"
    response = httpx.get(
        url,
        headers = {"User-Agent":"my-learning-project"},
    )
    if not (response.status_code == 200):
        raise ValueError(f"no Wikipedia page with exactly {topic} as its title. Try a shorter title, just a name or a single subject.")
    return response.json()["extract"]

def safe_path(path:str)->Path:
    p = (WORKSPACE/path).resolve()
    if not (p.is_relative_to(WORKSPACE.resolve())):
        raise ValueError("the path of the file is outside the workspace, hence not allowed")
    return p

def get_current_time()->str:
    """returns a nicely formatted string with the weekday, date and time, use this only when user asks about current time or you need to know today's date or time."""
    now = datetime.now()
    return now.strftime("Day: %A, Date: %d %B %Y,Time: %H:%M")

def add_numbers(num1:int, num2:int)->int:
    """takes two integers and returns their sum"""
    return int(num1)+int(num2)

def read_file(path:str)->str:
    """reads a text file using its name from the workspace folder where path is relative to workspace and returns its content. use this when the user asks about a file"""
    p = safe_path(path)
    with open(p, "r", encoding="utf-8") as f:
        text = f.read()
    return text

def list_files(path:str = "")->str:
    """lists all the file available in the workspace from an optional folder inside the workspace, which defaults to the workspace itself."""
    loc = safe_path(path)
    lst = []
    for item in loc.iterdir():
        if(item.is_dir()):
            lst.append('/'+item.name)
        else:
            lst.append(item.name)
    a = "\n".join(lst)
    return a

TOOLS = {
    "add_numbers" : add_numbers,
    "read_file" : read_file,
    "get_current_time" : get_current_time,
    "list_files" : list_files,
    "search_wiki":search_wiki,
}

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
        
        if rounds > 10:
            print("too many rounds")
            break
        
        b = ollama.chat(model="qwen2.5:7b", messages=message, tools=list(TOOLS.values()))
        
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
                        result = func(**args)
                except Exception as e:
                    result="something went wrong:" + str(e)
                
                message.append({"role":"tool","content":str(result), "tool_name":names})
                print(f"tool: {names}  {args} -> {result}")
        else:
            print(b["message"]["content"])    
            message.append({"role":"assistant","content":b["message"]["content"]})
            break