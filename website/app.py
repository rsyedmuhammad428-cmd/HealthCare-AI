import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from healthcare.graph import chat
from healthcare.report_parser import ALLOWED_EXTENSIONS, analyze_report_health, build_report, parse_medical_report
from healthcare.routing import is_followup, refers_to_report
from website.auth import create_token, hash_password, verify_password, verify_token
from website.database import (
    clear_history,
    create_user,
    delete_report,
    get_chat_history,
    get_health_profile,
    get_latest_report,
    get_report_by_id,
    get_user,
    get_user_reports,
    save_chat,
    save_health_profile,
    save_medical_report,
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
HISTORY_TURNS = 5
GUEST_HISTORY_CHARS = 2000

app = FastAPI(title="HealthCare AI Chatbot")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
STATIC_DIR = PROJECT_ROOT / "static"
TEMPLATES_DIR = PROJECT_ROOT / "website" / "templates"
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(PROJECT_ROOT / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


class Turn(BaseModel):
    message: str = ""
    response: str = ""
    intent: Optional[str] = None


class ChatRequest(BaseModel):
    message: str = Field(..., max_length=8000)
    token: Optional[str] = None
    # Guests have no stored history, so the browser sends the last few turns.
    history: list[Turn] = Field(default_factory=list)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=40)
    email: str = Field(..., max_length=120)
    password: str = Field(..., min_length=6, max_length=72)


class LoginRequest(BaseModel):
    username: str
    password: str


# ── Helpers ──────────────────────────────────────────────────────────────────

def static_asset_version(name: str) -> str:
    """Cache-busting token based on the file's modification time."""
    try:
        return str(int((STATIC_DIR / name).stat().st_mtime))
    except OSError:
        return "1"


def current_user_id(token: Optional[str]) -> Optional[int]:
    """User id for a valid token; None for guests. Guests are never stored under a shared id."""
    payload = verify_token(token)
    return payload.get("user_id") if payload else None


def require_user_id(token: Optional[str]) -> int:
    user_id = current_user_id(token)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Please log in again.")
    return user_id


def load_history(user_id: Optional[int], client_history: list[Turn]) -> list[dict]:
    if user_id is not None:
        return get_chat_history(user_id, limit=HISTORY_TURNS)
    return [
        {"message": t.message[:GUEST_HISTORY_CHARS], "response": t.response[:GUEST_HISTORY_CHARS], "intent": t.intent}
        for t in client_history[-HISTORY_TURNS:]
    ]


def safe_filename(name: str) -> str:
    """Strip directories and unusual characters (prevents path traversal like '../../app.py')."""
    base = Path(name or "upload").name
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._") or "upload"
    return base[-100:]


async def save_and_parse_upload(file: UploadFile, user_id: Optional[int]) -> tuple[Path, int, dict]:
    """Validate, store and parse an upload. Returns (path, size, parse_result)."""
    original = file.filename or "upload"
    if Path(original).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Allowed: PDF, JPG, PNG, BMP, TIFF, DOCX, TXT.")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File size must be under 10 MB.")
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    folder = UPLOAD_DIR / (str(user_id) if user_id is not None else "guest")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex[:12]}_{safe_filename(original)}"
    path.write_bytes(data)

    result = await run_in_threadpool(parse_medical_report, str(path))
    if not result["success"]:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=result.get("error") or "Could not read this file.")
    return path, len(data), result


# ── Pages & auth ─────────────────────────────────────────────────────────────

@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "script_js_version": static_asset_version("script.js"),
            "upload_js_version": static_asset_version("upload.js"),
        },
    )


@app.get("/api/health")
async def health():
    return {"status": "healthy", "message": "HealthCare AI is running!"}


@app.post("/api/register")
def register(req: RegisterRequest):
    if not create_user(req.username.strip(), req.email.strip(), hash_password(req.password)):
        raise HTTPException(status_code=400, detail="Username or email already exists!")
    return {"message": "Registration successful!", "status": "ok"}


@app.post("/api/login")
def login(req: LoginRequest):
    user = get_user(req.username.strip())
    if not user or not verify_password(req.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid username or password!")
    token = create_token({"user_id": user["id"], "username": user["username"]})
    return {"token": token, "username": user["username"], "status": "ok"}


# ── Chat ─────────────────────────────────────────────────────────────────────
# Sync endpoints run in FastAPI's thread pool, so a slow LLM call
# doesn't block other users' requests.

@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    try:
        user_id = current_user_id(req.token)
        history = load_history(user_id, req.history)
        last_intent = (history[-1].get("intent") if history else None) or None

        # Follow-up questions about a previously uploaded report get that report as context.
        report = None
        if user_id is not None and (
            refers_to_report(req.message) or (last_intent == "report" and is_followup(req.message))
        ):
            latest = get_latest_report(user_id)
            if latest and latest["text"]:
                report = build_report(latest["filename"], latest["text"])

        result = chat(req.message, history, last_intent=last_intent, report=report)
        if user_id is not None:
            save_chat(user_id, req.message, result["response"], result["intent"])
        return {"response": result["response"], "intent": result["intent"], "status": "ok"}
    except Exception:
        import traceback
        traceback.print_exc()
        return {"response": "Sorry, something went wrong. Please try again.", "intent": "error", "status": "error"}


@app.post("/api/chat-upload")
async def chat_upload(message: str = Form(""), token: str = Form(""), history: str = Form("[]"),
                      file: UploadFile = File(None)):
    """Chat turn with an optional attached file; the file's text is given to the report agent."""
    user_id = current_user_id(token)
    try:
        client_history = [Turn(**t) for t in json.loads(history or "[]")][-HISTORY_TURNS:]
    except (ValueError, TypeError):
        client_history = []
    chat_history = load_history(user_id, client_history)
    message = (message or "").strip()

    if not file or not file.filename:
        result = await run_in_threadpool(chat, message, chat_history)
    else:
        path, size, parsed = await save_and_parse_upload(file, user_id)
        report = build_report(file.filename, parsed["text"])
        question = message or "Please explain this report: summarise the key findings and flag any abnormal values."
        result = await run_in_threadpool(chat, question, chat_history, None, report)

        if user_id is not None:
            save_medical_report(
                user_id=user_id, filename=file.filename, file_path=str(path), file_type=parsed["file_type"],
                file_size=size, extracted_text=parsed["text"], vitals_json=json.dumps(report["vitals"]),
                analysis_summary=result["response"], pages=parsed["pages"],
            )
        else:
            path.unlink(missing_ok=True)  # guests' medical files are not kept on the server
        message = message or f"Analyze {file.filename}"

    if user_id is not None:
        save_chat(user_id, message, result["response"], result["intent"])
    return {"status": "ok", "response": result["response"], "intent": result["intent"]}


@app.get("/api/history")
def get_history(token: str):
    return {"history": get_chat_history(require_user_id(token), limit=50), "status": "ok"}


@app.post("/api/clear")
def clear(token: str):
    clear_history(require_user_id(token))
    return {"message": "History cleared!", "status": "ok"}


# ── Reports ──────────────────────────────────────────────────────────────────

@app.post("/api/upload-report")
async def upload_report(token: str, file: UploadFile = File(...)):
    user_id = require_user_id(token)
    path, size, parsed = await save_and_parse_upload(file, user_id)
    report = build_report(file.filename, parsed["text"])
    result = await run_in_threadpool(
        chat, "Please explain this report: summarise the key findings and flag any abnormal values.", [], None, report
    )
    report_id = save_medical_report(
        user_id=user_id, filename=file.filename, file_path=str(path), file_type=parsed["file_type"],
        file_size=size, extracted_text=parsed["text"], vitals_json=json.dumps(report["vitals"]),
        analysis_summary=result["response"], pages=parsed["pages"],
    )
    return {
        "status": "ok",
        "report_id": report_id,
        "filename": file.filename,
        "pages": parsed["pages"],
        "vitals": report["vitals"],
        "flags": analyze_report_health(report["vitals"]),
        "analysis": result["response"],
        "message": "Report uploaded and analyzed successfully!",
    }


@app.get("/api/reports")
def get_reports(token: str):
    return {"reports": get_user_reports(require_user_id(token), limit=20), "status": "ok"}


@app.get("/api/report/{report_id}")
def get_report(report_id: int, token: str):
    report = get_report_by_id(report_id, require_user_id(token))
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    text = report["extracted_text"] or ""
    return {
        "status": "ok",
        "report": {
            "id": report["id"],
            "filename": report["filename"],
            "file_type": report["file_type"],
            "pages": report["pages"],
            "uploaded_at": report["uploaded_at"],
            "vitals": json.loads(report["vitals_json"]) if report["vitals_json"] else {},
            "analysis": report["analysis_summary"],
            "extracted_text_preview": text[:500] + ("..." if len(text) > 500 else ""),
        },
    }


@app.delete("/api/report/{report_id}")
def delete_report_endpoint(report_id: int, token: str):
    user_id = require_user_id(token)
    report = get_report_by_id(report_id, user_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    Path(report["file_path"]).unlink(missing_ok=True)
    delete_report(report_id, user_id)
    return {"status": "ok", "message": "Report deleted"}


# ── Health profile ───────────────────────────────────────────────────────────

@app.post("/api/health-profile")
def update_health_profile(token: str, profile: dict):
    save_health_profile(
        user_id=require_user_id(token),
        conditions=json.dumps(profile.get("conditions", [])),
        medications=json.dumps(profile.get("medications", [])),
        allergies=json.dumps(profile.get("allergies", [])),
        blood_type=profile.get("blood_type"),
        dob=profile.get("dob"),
        gender=profile.get("gender"),
    )
    return {"status": "ok", "message": "Health profile updated"}


@app.get("/api/health-profile")
def get_user_health_profile(token: str):
    profile = get_health_profile(require_user_id(token))
    if not profile:
        return {"status": "ok", "profile": None}
    return {
        "status": "ok",
        "profile": {
            "conditions": json.loads(profile["conditions"] or "[]"),
            "medications": json.loads(profile["medications"] or "[]"),
            "allergies": json.loads(profile["allergies"] or "[]"),
            "blood_type": profile["blood_type"],
            "dob": profile["dob"],
            "gender": profile["gender"],
        },
    }
