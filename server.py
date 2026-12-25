from fastapi import FastAPI, HTTPException, Depends, APIRouter
from fastapi.security import APIKeyHeader
from tools import get_current_time, add_numbers, Sandbox, make_tools, safe_path, write_text, SandboxGone
from config import API_KEY, SYSTEM_PROMPT, MAX_SESSIONS,SESSION_IDLE_TIMEOUT, HIDE_DOCS, APPROVAL_TIMEOUT, HERE, WORKSPACE, MODELS, MAX_FILE_SIZE, MAX_FILES
from pydantic import BaseModel
import uuid
import subprocess
from contextlib import asynccontextmanager
from agent import agent_turn
from coder import fix, is_test_file
import secrets
import time
import threading
from fastapi.responses import FileResponse
import shutil

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

class AddRequest(BaseModel):
    num1: int
    num2: int

class MessageRequest(BaseModel):
    text: str


class SessionRequest(BaseModel):
    model: str | None = None      # None means the default model


class ApproveRequest(BaseModel):
    id: str 
    allow: bool

class FileRequest(BaseModel):
    path: str
    content: str

def require_api_key(key: str | None = Depends(api_key_header)):
    if key is None or not secrets.compare_digest(key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

router = APIRouter(dependencies=[Depends(require_api_key)])

def cleanup_leftover_sandboxes():
    result = subprocess.run(
        [
            "docker",
            "ps",
            "-aq",
            "--filter",
            "name=agent-server-",
        ],
        capture_output=True,
        text= True,
    )
    ids = result.stdout.split()
    if ids:
        subprocess.run(["docker", "rm", "-f"] + ids, capture_output=True)

def expire_idle_sessions():
    now = time.monotonic()
    expired = []
    for session_id, session in SESSIONS.items():
        if session["lock"].locked():
            continue
        if now-session["last_used"]> SESSION_IDLE_TIMEOUT:
            expired.append(session_id)

    for session_id in expired:                         
        SESSIONS[session_id]["sandbox"].discard()
        del SESSIONS[session_id]                         

@asynccontextmanager
async def lifespan(app):
    if not API_KEY:
        raise RuntimeError("AGENT_API_KEY is not set. Put it in .env before starting the server.")
    cleanup_leftover_sandboxes()
    shutil.rmtree(WORKSPACE / "server", ignore_errors=True)
    yield
    for session in SESSIONS.values():
        session["sandbox"].discard()

app = FastAPI(lifespan=lifespan, docs_url=None if HIDE_DOCS else "/docs", redoc_url= None if HIDE_DOCS else "/redoc", openapi_url=None if HIDE_DOCS else "/openapi.json", )
SESSIONS = {}
DEFAULT_TASK = "The tests in this folder are failing. Find the bug and fix it."
SESSIONS_LOCK = threading.Lock()


@router.get("/hello")
def hello():
    return {"message": "hi"}


@router.get("/time")
def current_time():
    return {"time": get_current_time()}


@router.post("/add")
def add(req: AddRequest):
    return {"result": add_numbers(req.num1, req.num2)}


@router.get("/models")
def list_models():
    return {"models": MODELS, "default": MODELS[0]}


@router.post("/sessions")
def create_sessions(req: SessionRequest | None = None):
    model = (req.model if req else None) or MODELS[0]
    if model not in MODELS:
        raise HTTPException(status_code=400, detail="Unknown model. GET /models lists the ones this server allows.")
    with SESSIONS_LOCK:
        expire_idle_sessions()
        if len(SESSIONS)>=MAX_SESSIONS:
            raise HTTPException(status_code=429, detail= f"Too many requests. Session limit ({MAX_SESSIONS}) reached. Delete a session first, then retry.")
        session_id = uuid.uuid4().hex[:8]
        sandbox = Sandbox(session_id = session_id, owner="server")
        sandbox.start()
        tools = make_tools(sandbox)

        SESSIONS[session_id] = {
            "message": [{"role": "system", "content": SYSTEM_PROMPT}],
            "sandbox": sandbox,
            "tools": tools,
            "model": model,
            "last_used": time.monotonic(),
            "lock": threading.Lock(),
            "pending": None,
        }

        return {"session_id": session_id, "model": model}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    with SESSIONS_LOCK:
        if session_id not in SESSIONS:
            raise HTTPException(status_code=404, detail="Session Not Found")

        session = SESSIONS.pop(session_id)         # removes it and gives it to us
        session["sandbox"].discard()
        if session["pending"]:
            session["pending"]["event"].set()      # stop waiting: nobody can answer any more
    return {"deleted": session_id}

@router.post("/sessions/{session_id}/files")
def upload_file(session_id: str, req: FileRequest):
    with SESSIONS_LOCK:
        if session_id not in SESSIONS:
            raise HTTPException(status_code=404, detail="Session Not Found")
        session = SESSIONS[session_id]
        session["last_used"] = time.monotonic()

    if len(req.content) > MAX_FILE_SIZE:                             # the size limit
        raise HTTPException(status_code=413, detail=f"That file is too big. The limit is {MAX_FILE_SIZE} characters.")
    if not session["lock"].acquire(blocking=False):
        raise HTTPException(status_code=409, detail="The agent is still working. Wait for it to finish, then upload again.")
    try:
        workspace = session["sandbox"].workspace
        count = sum(1 for file in workspace.rglob("*") if file.is_file())
        if count >= MAX_FILES and not safe_path(workspace, req.path).is_file():      # the file limit
            raise HTTPException(status_code=409, detail=f"This session already has {MAX_FILES} files, which is the limit.")
        write_text(workspace, req.path, req.content)               # the file's text
    except (ValueError, OSError):
        raise HTTPException(status_code=400, detail="That file name can't be used.")
    finally:
        session["lock"].release()
    return {"uploaded": req.path}

def run_fix(session, task, approve, on_tool) -> str:
    """Handle a /fix message, and add it to the conversation so the agent can talk about it later."""
    workspace = session["sandbox"].workspace
    if not any(is_test_file(file.name) for file in workspace.rglob("*.py")):      # is there a test file?
        return "There are no tests in this workspace. /fix needs at least one test file, like test_cart.py, to know when the bug is fixed."
    reply = fix(task, session["sandbox"], approve, on_tool, model=session["model"])
    session["message"].append({"role": "user", "content": f"/fix {task}"})
    session["message"].append({"role": "assistant", "content": reply})
    return reply

@router.post("/sessions/{session_id}/messages")
def send_message(session_id: str, req: MessageRequest):
    with SESSIONS_LOCK:
        if session_id not in SESSIONS:
            raise HTTPException(status_code=404, detail="Session Not Found")
        session = SESSIONS[session_id]
        session["last_used"] = time.monotonic()

    tool_calls = []                              

    def web_approve(name, args) -> bool:
        event = threading.Event()
        pending = {
            "id": uuid.uuid4().hex,
            "name": name,
            "args": args,
            "event": event,
            "allow": False,
        }
        session["pending"] = pending
        pending["event"].wait(timeout=APPROVAL_TIMEOUT)
        session["pending"] = None
        return pending["allow"]

    def web_log(name, args, result):
        if session["sandbox"].discarded:
            raise SandboxGone("This session was deleted.")
        tool_calls.append({"name": name, "args": args, "result": str(result)[:500]})

    if not session["lock"].acquire(blocking=False):
        raise HTTPException(status_code=409, detail="This session is still answering a previous message. Wait for it to finish, then try again.")
    try:
        command, _, task = req.text.strip().partition(" ")
        if command == "/fix":
            reply = run_fix(session, task.strip() or DEFAULT_TASK, web_approve, web_log)
        else:
            reply = agent_turn(session["message"], req.text, session["tools"], web_approve, web_log, model=session["model"])
        session["last_used"] = time.monotonic()   
    except SandboxGone:
        raise HTTPException(status_code=404, detail="Session Not Found")
    finally:
        session["lock"].release()

    return {"reply": reply, "tool_calls": tool_calls}


@router.get("/sessions/{session_id}/pending")
def get_pending(session_id: str):
    with SESSIONS_LOCK:
        if session_id not in SESSIONS:                                  
            raise HTTPException(status_code=404, detail="Session Not Found")
        pending = SESSIONS[session_id]["pending"]

    if pending is None:
        return {"pending": None}
    return {"pending": {"id": pending["id"], "name": pending["name"], "args": pending["args"]}}


@router.post("/sessions/{session_id}/approve")
def approve(session_id: str, req: ApproveRequest):
    with SESSIONS_LOCK:
        if session_id not in SESSIONS:
            raise HTTPException(status_code=404, detail="Session Not Found")
        pending = SESSIONS[session_id]["pending"]

    if pending is None or pending["id"] != req.id or pending["event"].is_set():
        raise HTTPException(status_code=409, detail="That request is no longer waiting for an answer.")
    pending["allow"] = req.allow
    pending["event"].set()  
    return {"approved": req.allow}

app.include_router(router)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "static" / "index.html")