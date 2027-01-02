import json
import os
import threading
import time
import uuid
import hmac
from collections import OrderedDict, defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from app.assist.triage import triage
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.generation.answer import ask
from app.generation.llm import llm_enabled
from fastapi.staticfiles import StaticFiles
from app.generation.rewrite import standalone
from app.registry import get_app
load_dotenv()

ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
    if o.strip()
]
PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
FEEDBACK_PER_MINUTE = 20
DAILY_LLM_LIMIT = int(os.getenv("DAILY_LLM_LIMIT", "200"))
CACHE_SIZE = 200
CACHE_TTL = 3600   # seconds
WEB_DIR = Path("web")
LOG_DIR = Path("logs")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.retrieval.search import search
    search("warm up", n_results=1)   # load the search models now so the first student isn't kept waiting
    yield


app = FastAPI(title="CUSTECH AI Core", version="0.2", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")

class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[str] = Field(default_factory=list, max_length=3)
    app: str = "custech-bot"

class FeedbackRequest(BaseModel):
    id: str = Field(min_length=4, max_length=32)
    rating: Literal["up", "down"]
    comment: str = Field(default="", max_length=300)


# ---- per-visitor rate limits ------------------------------------------------
_recent: dict[str, deque] = defaultdict(deque)
_recent_feedback: dict[str, deque] = defaultdict(deque)


def check_rate(ip: str, bucket: dict[str, deque], limit: int) -> None:
    now = time.time()
    q = bucket[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute and try again.")
    q.append(now)


# ---- daily cap on model calls ----------------------------------------------
_day = {"date": "", "count": 0}


def llm_allowed() -> bool:
    today = time.strftime("%Y-%m-%d")
    if _day["date"] != today:
        _day.update(date=today, count=0)
    return _day["count"] < DAILY_LLM_LIMIT


# ---- answer cache -----------------------------------------------------------
_cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()


def cache_get(key: str) -> dict | None:
    item = _cache.get(key)
    if item and time.time() - item[0] < CACHE_TTL:
        _cache.move_to_end(key)
        return item[1]
    _cache.pop(key, None)
    return None


def cache_put(key: str, value: dict) -> None:
    _cache[key] = (time.time(), value)
    _cache.move_to_end(key)
    while len(_cache) > CACHE_SIZE:
        _cache.popitem(last=False)


# ---- question and feedback log ---------------------------------------------
_log_lock = threading.Lock()


def log_event(filename: str, record: dict) -> None:
    """Append one JSON line. Logging must never break an answer, so errors are ignored."""
    try:
        LOG_DIR.mkdir(exist_ok=True)
        record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
        with _log_lock, open(LOG_DIR / filename, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def outcome_of(result: dict) -> str:
    if result["mode"] == "search":
        return "search_only"
    return "answered" if result["sources"] else "no_answer"


# ---- routes -----------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "ai_answers": llm_enabled()}


@app.post("/api/ask")
def api_ask(body: AskRequest, request: Request) -> dict:
    ip = request.client.host if request.client else "unknown"
    check_rate(ip, _recent, PER_MINUTE)
    app_config = get_app(body.app)
    if not app_config or app_config.get("type") == "triage":
        raise HTTPException(status_code=404, detail="Unknown application.")

    question = body.question.strip()
    if body.history and llm_enabled() and llm_allowed():
        _day["count"] += 1
        asked, question = question, standalone(question, body.history)
        log_event("rewrites.jsonl", {"asked": asked, "searched": question})
    key = body.app + "|" + " ".join(question.lower().split())
    qid = uuid.uuid4().hex[:12]

    cached = cache_get(key)
    if cached:
        log_event("questions.jsonl", {"id": qid, "app": body.app, "question": question,
                                       "outcome": outcome_of(cached), "cached": True})
        return {**cached, "cached": True, "id": qid}

    ai_on = llm_enabled()
    use_llm = ai_on and llm_allowed()
    if use_llm:
        _day["count"] += 1

    result = ask(question, use_llm=use_llm, app=app_config)
    if ai_on and not use_llm:
        result["notice"] = ("The daily limit for AI-written answers has been reached. "
                            "Showing the most relevant passages instead.")
    if result["mode"] == "answer":
        cache_put(key, result)

    log_event("questions.jsonl", {"id": qid, "app": body.app, "question": question,
                                   "outcome": outcome_of(result), "cached": False,
                                   "cited": [g["title"] for g in result["sources"]]})
    return {**result, "cached": False, "id": qid}

@app.post("/api/feedback")
def api_feedback(body: FeedbackRequest, request: Request) -> dict:
    ip = request.client.host if request.client else "unknown"
    check_rate(ip, _recent_feedback, FEEDBACK_PER_MINUTE)
    log_event("feedback.jsonl", {"id": body.id, "rating": body.rating, "comment": body.comment.strip()})
    return {"status": "ok"}

class TriageRequest(BaseModel):
    description: str = Field(min_length=5, max_length=1000)


@app.post("/api/v1/triage")
def api_triage(body: TriageRequest, request: Request) -> dict:
    expected = os.getenv("SERVICE_KEY", "")
    given = request.headers.get("x-service-key", "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Not allowed.")
    check_rate(client_ip(request) if "client_ip" in globals() else request.client.host, _recent, 30)
    use_llm = llm_enabled() and llm_allowed()
    if use_llm:
        _day["count"] += 1
    return triage(body.description, use_llm)

@app.get("/")
def home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")