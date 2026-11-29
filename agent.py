from pathlib import Path
from datetime import datetime
import ollama
import httpx

HERE = Path(__file__).parent
WORKSPACE = (HERE)/"workspace"
URL = "https://en.wikipedia.org/w/api.php"

message = [
    {"role":"system","content":"You are a helpful assistant, which only uses tools whenever they help answer the question, without asking first.. You must reply normally for casual chats. Dont hallucinate tools. When you use a search tool, answer only from what the tool returned. If the result doesn't contain the answer, say you couldn't find it. Don't guess. if the user asks you to write or change something but doesn't say exactly what, ask them first, before using any tool."},
]

def search_wiki(topic:str)->str:
    """use this first to search for pages about peoples, places, or things on wikipedia and find titles. use short keywords, not questions"""
    response = httpx.get(
        URL,
        params={"action" : "query", "list" : "search", "srsearch" : topic, "format" : "json"},
        headers = {"User-Agent":"my-learning-project"},
    )
    result = response.json()["query"]["search"]
    if not (result):
        raise ValueError(f"{topic} not found in any pages of wikipedia")
    titles = []
    for r in result[:5]:
        titles.append(r["title"])
    return "\n".join(titles)+"\nNext step: call get_wiki_page with one of these titles, and a focus keyword like a name."

def get_wiki_page(title: str, focus:str = "")->str:
    """reads the Wikipedia page, using a title from search_wiki, focus is optional: a specific name or keyword to jump to in a long page (e.g. a character's name). Avoid common words."""
    response = httpx.get(
            URL,
            params={"action" : "query", "prop" : "extracts", "explaintext" : 1, "redirects" : 1 , "titles" : title, "format" : "json"},
            headers = {"User-Agent":"my-learning-project"},
        )
    page = list(response.json()["query"]["pages"].values())[0]
    result = page.get("extract")
    if not (result):
        raise ValueError(f"{title} not found")
    idx = result.lower().find(focus.lower())
    if(idx!=-1):
        return result[max(0,idx-500):idx+3500]
    else:
        return f"{focus} not found in the page but page's content are: " + result[:4000]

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

def write_file(path:str, content:str)->str:
    """Write text to a file in the workspace (path is relative to the workspace). Warning: this REPLACES the file's entire contents if it already exists. To add to a file, use append_file."""
    p = safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return f"wrote {len(content)} characters to {path}"

def append_file(path:str, content:str)->str:
    """Add text to the END of a file without erasing anything. Use this whenever the user wants to add something (a task, a line, a note) to a file. Path is relative to the workspace."""
    p = safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(content)
    return f"appended {len(content)} characters to {path}"

DANGEROUS = {"write_file"}

TOOLS = {
    "add_numbers" : add_numbers,
    "read_file" : read_file,
    "get_current_time" : get_current_time,
    "list_files" : list_files,
    "search_wiki":search_wiki,
    "get_wiki_page":get_wiki_page,
    "write_file":write_file,
    "append_file":append_file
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