from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

MODEL = os.environ.get("LLM_MODEL","qwen2.5:7b")
MODELS = list(dict.fromkeys([MODEL] + [m.strip() for m in os.environ.get("LLM_MODELS", "").split(",") if m.strip()]))
HIDE_DOCS = os.environ.get("HIDE_DOCS", "false").lower() == "true"
MAX_ROUNDS = 10
HERE = Path(__file__).parent
WORKSPACE = (HERE)/"workspace"
URL = "https://en.wikipedia.org/w/api.php"
SYSTEM_PROMPT = "You are a helpful assistant, which only uses tools whenever they help answer the question, without asking first. You must reply normally for casual chats. Dont hallucinate tools. When you use a search tool, answer only from what the tool returned. If the result doesn't contain the answer, say you couldn't find it. Don't guess. Results from earlier tool calls in this conversation count as sources too, so use them before searching again. If the user asks you to write or change something but doesn't say exactly what, ask them first, before using any tool. if a tool returns an error, fix the problem and call the tool again. Don't just show the user the corrected code. Variables from earlier run_python calls are still available. Don't redefine them."
HEADERS = {"User-Agent":"my-learning-project"}
SANDBOX_IMAGE = "sayso-sandbox"
TESTS_TIMEOUT = 60
SANDBOX_TIMEOUT = 10
SANDBOX_MEMORY = "256m"
API_KEY = os.environ.get("AGENT_API_KEY")
MAX_SESSIONS = 3
SESSION_IDLE_TIMEOUT = 600
LLM_BASE_URL = os.environ.get("LLM_BASE_URL","http://localhost:11434/v1")
if "LLM_BASE_URL" in os.environ and "LLM_MODEL" not in os.environ:
    raise RuntimeError("LLM_BASE_URL is set but LLM_MODEL isn't. Set both in .env, or remove both to use local Ollama.")
LLM_API_KEY = os.environ.get("LLM_API_KEY","ollama")
SANDBOX_PIDS = "64"
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT","60"))
LLM_MAX_RETRIES = int(os.environ.get("LLM_MAX_RETRIES","2"))
APPROVAL_TIMEOUT = 120
MAX_FILE_SIZE = 100_000 
MAX_FILES = 50 