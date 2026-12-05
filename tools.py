from config import URL, WORKSPACE, HEADERS, SANDBOX_MEMORY, SANDBOX_TIMEOUT, SANDBOX_IMAGE
from pathlib import Path
from datetime import datetime
import subprocess
import uuid
import httpx

# helper, not a tool: keeps all file access inside the workspace
def safe_path(path:str)->Path:
    p = (WORKSPACE/path).resolve()
    if not (p.is_relative_to(WORKSPACE.resolve())):
        raise ValueError("the path of the file is outside the workspace, hence not allowed")
    return p

def search_wiki(topic:str)->str:
    """use this first to search for pages about peoples, places, or things on wikipedia and find titles. use short keywords, not questions. These are only page titles, they do not contain the answer. You must call get_wiki_page on one of them before answering."""
    response = httpx.get(
        URL,
        params={"action" : "query", "list" : "search", "srsearch" : topic, "format" : "json"},
        headers = HEADERS,
    )
    result = response.json()["query"]["search"]
    if not (result):
        raise ValueError(f"{topic} not found in any pages of wikipedia")
    titles = []
    for r in result[:5]:
        titles.append(r["title"])
    return "\n".join(titles)+"\nThese are only page titles, they do not contain the answer. Next, you must call get_wiki_page with one of these titles and a focus keyword, like a name, before answering."

def get_wiki_page(title: str, focus:str = "")->str:
    """reads the Wikipedia page, using a title from search_wiki, focus is optional: a specific name or keyword to jump to in a long page (e.g. a character's name). Avoid common words."""
    response = httpx.get(
            URL,
            params={"action" : "query", "prop" : "extracts", "explaintext" : 1, "redirects" : 1 , "titles" : title, "format" : "json"},
            headers = HEADERS,
        )
    data = response.json()
    redirects = data["query"].get("redirects", [])
    page = list(data["query"]["pages"].values())[0]
    result = page.get("extract")
    if not (result):
        raise ValueError(f"{title} not found")
    idx = -1
    if redirects:
        fragment = redirects[0].get("tofragment")
        if fragment:
            idx = result.find(f"= {fragment} =")
            if idx == -1:
                idx = result.find(f"\n{fragment} (")
    if(idx == -1 and focus):
        idx = result.lower().find(focus.lower())
    if(idx!=-1):
        return result[max(0,idx-500):idx+3500]
    else:
        return f"{focus} not found in the page but page's content are: " + result[:4000]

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

def run_python(code:str) -> str:
    """Runs the python code in an isolated container and returns what it prints. only print() output comes back, so always print the result. there's no internet, so dont try to download anything. where each calls starts fresh, no variables or files are kept between calls. use it while: calculations, data processing or testing code"""
    name = f"agent-{uuid.uuid4().hex[:8]}"
    try:
        result = subprocess.run(
            ["docker","run","--rm",
            "--name", name,
            "--network", "none",
            "--memory", SANDBOX_MEMORY,
            SANDBOX_IMAGE, 
            "python","-c",code],
            capture_output=True,
            text=True,
            timeout=SANDBOX_TIMEOUT,
        )

    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        return f"timed out!, container killed, exceeded timeout of {SANDBOX_TIMEOUT} seconds. Check for infinite loops or very slow code."

    if result.returncode == 137:
        return f"killed, used more than {SANDBOX_MEMORY} of memory"

    output = result.stdout
    if result.stderr:
        output += "\n" + result.stderr

    if result.returncode != 0:
        output = f"exit code {result.returncode}\n" + output

    if not output.strip():
        return "Your code ran but printed nothing, so you have NOT seen any result. Wrap the value in print(...) and run it again. Do not guess the answer"

    if len(output) > 4000:
        output = output[:4000]+"\n the output was cut off as it exceeded the letter limit"

    return output

DANGEROUS = {"write_file"}

TOOLS = {
    "add_numbers" : add_numbers,
    "read_file" : read_file,
    "get_current_time" : get_current_time,
    "list_files" : list_files,
    "search_wiki":search_wiki,
    "get_wiki_page":get_wiki_page,
    "write_file":write_file,
    "append_file":append_file,
    "run_python":run_python
}