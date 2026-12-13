from fastapi import FastAPI, HTTPException
from tools import get_current_time, add_numbers, Sandbox, make_tools
from config import SYSTEM_PROMPT
from pydantic import BaseModel
import uuid
import subprocess
from contextlib import asynccontextmanager


class AddRequest(BaseModel):
    num1: int
    num2: int


def cleanup_leftover_sandboxes():
    result = subprocess.run(
        [
            "docker",
            "ps",
            "-aq",
            "--filter",
            "name=agent-session-",
        ],
        capture_output=True,
        text= True,
    )
    ids = result.stdout.split()
    if ids:
        subprocess.run(["docker", "rm", "-f"] + ids, capture_output=True)

@asynccontextmanager
async def lifespan(app):
    cleanup_leftover_sandboxes()
    yield
    for session in SESSIONS.values():
        session["sandbox"].stop()

app = FastAPI(lifespan=lifespan)
SESSIONS = {}


@app.get("/hello")
def hello():
    return {"message": "hi"}


@app.get("/time")
def current_time():
    return {"time": get_current_time()}


@app.post("/add")
def add(req: AddRequest):
    return {"result": add_numbers(req.num1, req.num2)}


@app.post("/sessions")
def create_sessions():
    session_id = uuid.uuid4().hex[:8]
    sandbox = Sandbox()
    sandbox.start()
    tools = make_tools(sandbox)

    SESSIONS[session_id] = {
        "message": [{"role": "system", "content": SYSTEM_PROMPT}],
        "sandbox": sandbox,
        "tools": tools,
    }

    return {"session_id": session_id}


@app.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    if session_id not in SESSIONS:
        raise HTTPException(status_code=404, detail="Session Not Found")

    SESSIONS[session_id]["sandbox"].stop()
    del SESSIONS[session_id]
    return {"deleted": session_id}
