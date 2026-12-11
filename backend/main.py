import os
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, Depends, HTTPException, Header, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from database import init_db, get_db, User, LearningModule, IS_POSTGRES
from auth import hash_password, verify_password, create_access_token, get_current_user
from ai_engine import (
    generate_learning_module,
    chat_with_tutor,
    get_env_api_key,
    get_active_model,
    set_active_model,
    list_supported_ai_models,
)

app = FastAPI(
    title="SkillMap AI API",
    description="AI Learning Path Architect & Personalized Free Resource Analyzer",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Ensure tables exist immediately on import as well as startup
init_db()


@app.on_event("startup")
def on_startup():
    init_db()


# -------------------- Pydantic Schemas --------------------

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class GenerateModuleRequest(BaseModel):
    skill: str = Field(..., min_length=1, max_length=120, examples=["Python", "C++", "React"])
    level: str = Field(..., examples=["Beginner", "Intermediate", "Advanced"])
    language: str = Field(default="English", examples=["English", "Bangla"])
    days: int = Field(..., ge=1, le=60, examples=[7])
    daily_hours: str = Field(default="2 hours", examples=["2 hours"])
    goal: str = Field(default="", max_length=500)
    model: Optional[str] = None


class ProgressUpdateRequest(BaseModel):
    completed_days: Optional[List[int]] = None
    completed_resources: Optional[List[str]] = None
    day_notes: Optional[Dict[str, str]] = None
    last_active_day: Optional[int] = None


class TutorChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    active_day: Optional[int] = 1
    model: Optional[str] = None


class SelectModelRequest(BaseModel):
    model: str = Field(..., min_length=2, max_length=120)


# -------------------- Helper Serializer --------------------

def serialize_module(mod: LearningModule, include_details: bool = True) -> Dict[str, Any]:
    progress = mod.progress or {"completed_days": [], "completed_resources": [], "day_notes": {}, "last_active_day": 1}
    completed_days = progress.get("completed_days", [])
    total_days = max(mod.days, 1)
    completion_pct = min(100, round((len(completed_days) / total_days) * 100))

    language = (mod.curriculum or {}).get("language", "English")

    data = {
        "id": mod.id,
        "title": mod.title,
        "skill": mod.skill,
        "level": mod.level,
        "language": language,
        "days": mod.days,
        "daily_hours": mod.daily_hours,
        "goal": mod.goal,
        "summary": mod.summary,
        "completion_pct": completion_pct,
        "completed_days_count": len(completed_days),
        "progress": progress,
        "created_at": mod.created_at.isoformat() if mod.created_at else None,
        "updated_at": mod.updated_at.isoformat() if mod.updated_at else None,
    }
    if include_details:
        data["curriculum"] = mod.curriculum
        data["chat_history"] = mod.chat_history or []
    return data


# -------------------- System & Config Endpoints --------------------

@app.get("/api/health")
def health_check():
    has_env_key = bool(get_env_api_key())
    return {
        "status": "ok",
        "service": "SkillMap AI Backend",
        "gemini_env_configured": has_env_key,
        "active_model": get_active_model(),
        "database": "PostgreSQL" if IS_POSTGRES else "SQLite",
    }


@app.get("/api/models")
async def get_ai_models():
    return await list_supported_ai_models()


@app.post("/api/models/select")
async def select_ai_model(req: SelectModelRequest):
    set_active_model(req.model)
    return await list_supported_ai_models()


# -------------------- Auth Endpoints --------------------

@app.post("/api/auth/register")
def register_user(req: RegisterRequest, db: Session = Depends(get_db)):
    email_clean = req.email.strip().lower()
    existing = db.query(User).filter(User.email == email_clean).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="An account with this email already exists")

    user = User(
        name=req.name.strip(),
        email=email_clean,
        password_hash=hash_password(req.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "name": user.name, "email": user.email},
    }


@app.post("/api/auth/login")
def login_user(req: LoginRequest, db: Session = Depends(get_db)):
    email_clean = req.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "name": user.name, "email": user.email},
    }


@app.get("/api/auth/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "name": current_user.name, "email": current_user.email}


# -------------------- Learning Module Endpoints --------------------

@app.post("/api/modules/generate")
async def create_and_generate_module(
    req: GenerateModuleRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_ai_model: Optional[str] = Header(default=None),
):
    chosen_model = (req.model or x_ai_model or get_active_model()).strip()
    curriculum = await generate_learning_module(
        skill=req.skill,
        level=req.level,
        days=req.days,
        daily_hours=req.daily_hours,
        goal=req.goal,
        language=req.language,
        model=chosen_model,
    )

    initial_progress = {
        "completed_days": [],
        "completed_resources": [],
        "day_notes": {},
        "last_active_day": 1,
    }

    is_bangla = req.language.strip().lower() in ("bangla", "bengali", "bn", "বাংলা")
    welcome_msg = {
        "role": "assistant",
        "content": (
            f"**{curriculum.get('title')}**-এ স্বাগতম! 🎯\nআজকের ভিডিও, ডকুমেন্টেশন বা প্র্যাকটিস নিয়ে যেকোনো প্রশ্ন করতে পারো।"
            if is_bangla
            else f"Welcome to **{curriculum.get('title')}**! 🎯\nAsk me anything about today's video, docs, or daily task."
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    new_mod = LearningModule(
        user_id=current_user.id,
        title=curriculum.get("title", f"{req.days}-Day {req.skill} Path"),
        skill=req.skill.strip(),
        level=req.level.strip(),
        days=req.days,
        daily_hours=req.daily_hours,
        goal=req.goal,
        summary=curriculum.get("summary", ""),
        curriculum=curriculum,
        progress=initial_progress,
        chat_history=[welcome_msg],
    )
    db.add(new_mod)
    db.commit()
    db.refresh(new_mod)

    return serialize_module(new_mod, include_details=True)


@app.get("/api/modules")
def list_user_modules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    modules = (
        db.query(LearningModule)
        .filter(LearningModule.user_id == current_user.id)
        .order_by(LearningModule.updated_at.desc())
        .all()
    )
    return [serialize_module(m, include_details=False) for m in modules]


@app.get("/api/modules/{module_id}")
def get_module_detail(
    module_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mod = (
        db.query(LearningModule)
        .filter(LearningModule.id == module_id, LearningModule.user_id == current_user.id)
        .first()
    )
    if not mod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning module not found")
    return serialize_module(mod, include_details=True)


@app.patch("/api/modules/{module_id}/progress")
def update_module_progress(
    module_id: int,
    req: ProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mod = (
        db.query(LearningModule)
        .filter(LearningModule.id == module_id, LearningModule.user_id == current_user.id)
        .first()
    )
    if not mod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning module not found")

    progress = dict(mod.progress or {"completed_days": [], "completed_resources": [], "day_notes": {}, "last_active_day": 1})
    if req.completed_days is not None:
        progress["completed_days"] = sorted(list(set(req.completed_days)))
    if req.completed_resources is not None:
        progress["completed_resources"] = list(set(req.completed_resources))
    if req.day_notes is not None:
        notes = dict(progress.get("day_notes", {}))
        notes.update(req.day_notes)
        progress["day_notes"] = notes
    if req.last_active_day is not None:
        progress["last_active_day"] = req.last_active_day

    mod.progress = progress
    mod.updated_at = datetime.now(timezone.utc)
    flag_modified(mod, "progress")
    db.commit()
    db.refresh(mod)
    return serialize_module(mod, include_details=True)


@app.post("/api/modules/{module_id}/chat")
async def tutor_chat(
    module_id: int,
    req: TutorChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_ai_model: Optional[str] = Header(default=None),
):
    mod = (
        db.query(LearningModule)
        .filter(LearningModule.id == module_id, LearningModule.user_id == current_user.id)
        .first()
    )
    if not mod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning module not found")

    chosen_model = (req.model or x_ai_model or get_active_model()).strip()

    history = list(mod.chat_history or [])
    user_entry = {
        "role": "user",
        "content": req.message.strip(),
        "day": req.active_day,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    history.append(user_entry)

    reply_text = await chat_with_tutor(
        module_data=serialize_module(mod, include_details=True),
        user_message=req.message.strip(),
        active_day=req.active_day,
        chat_history=history,
        model=chosen_model,
    )

    assistant_entry = {
        "role": "assistant",
        "content": reply_text,
        "day": req.active_day,
        "model": chosen_model,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    history.append(assistant_entry)

    mod.chat_history = history
    mod.updated_at = datetime.now(timezone.utc)
    flag_modified(mod, "chat_history")
    db.commit()
    db.refresh(mod)

    return {
        "reply": assistant_entry,
        "chat_history": mod.chat_history,
    }


@app.delete("/api/modules/{module_id}")
def delete_module(
    module_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mod = (
        db.query(LearningModule)
        .filter(LearningModule.id == module_id, LearningModule.user_id == current_user.id)
        .first()
    )
    if not mod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning module not found")

    db.delete(mod)
    db.commit()
    return {"status": "deleted", "id": module_id}


# -------------------- Static Frontend Serving (Production / Render) --------------------

_FRONTEND_DIST = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()

if (_FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_frontend(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API endpoint not found")

    index_file = _FRONTEND_DIST / "index.html"
    if not index_file.is_file():
        return {
            "service": "SkillMap AI API",
            "docs": "/docs",
            "health": "/api/health",
        }

    if full_path:
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if candidate.is_relative_to(_FRONTEND_DIST) and candidate.is_file():
            return FileResponse(str(candidate))

    return FileResponse(str(index_file))
