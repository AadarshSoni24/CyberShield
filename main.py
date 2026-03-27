from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import datetime
from sqlalchemy.orm import Session

from database import SessionLocal, init_db
from models import User as DBUser, GameSession as DBGameSession, ScenarioEvent as DBScenarioEvent

# ────────────────────────────────────────────────
# Lifespan (replaces deprecated @app.on_event)
# ────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print("✅ Database initialized")
    yield
    print("Server shutting down")

app = FastAPI(title="CyberShield API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ────────────────────────────────────────────────
# Pydantic models
# ────────────────────────────────────────────────

class UserCreate(BaseModel):
    name: str
    session_id: str
    timestamp: datetime.datetime

class GameSessionCreate(BaseModel):
    session_id: str
    score: int
    health: int
    level_reached: str
    accuracy: float
    total_time: int

class ScenarioEventCreate(BaseModel):
    session_id: str
    scenario_id: int
    action_taken: str
    reaction_time_ms: int
    hovered_url: bool
    inspected_headers: bool
    correct: bool

# ────────────────────────────────────────────────
# DB dependency
# ────────────────────────────────────────────────

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ────────────────────────────────────────────────
# Routes
# ────────────────────────────────────────────────

@app.get("/")
def read_root():
    return {"message": "CyberShield API is running ✅"}

@app.post("/users/")
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(DBUser).filter(DBUser.session_id == user.session_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Session ID already exists")
    db_user = DBUser(name=user.name, session_id=user.session_id, timestamp=user.timestamp)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return {"message": "User/session created", "session_id": user.session_id}

@app.post("/sessions/")
def save_session(session_data: GameSessionCreate, db: Session = Depends(get_db)):
    user = db.query(DBUser).filter(DBUser.session_id == session_data.session_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User/session not found")
    db_session = DBGameSession(
        session_id=session_data.session_id,
        score=session_data.score,
        health=session_data.health,
        level_reached=session_data.level_reached,
        accuracy=session_data.accuracy,
        total_time=session_data.total_time
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)
    return {"message": "Game session saved"}

@app.patch("/sessions/heartbeat")
def heartbeat_session(session_data: GameSessionCreate, db: Session = Depends(get_db)):
    """Save partial game state — called every 30s so mid-game data is not lost"""
    existing = db.query(DBGameSession).filter(
        DBGameSession.session_id == session_data.session_id
    ).first()
    if existing:
        # Update existing session
        existing.score = session_data.score
        existing.health = session_data.health
        existing.level_reached = session_data.level_reached
        existing.accuracy = session_data.accuracy
        existing.total_time = session_data.total_time
        db.commit()
        return {"message": "Session updated"}
    else:
        # Create new partial session
        user = db.query(DBUser).filter(DBUser.session_id == session_data.session_id).first()
        if not user:
            return {"message": "User not found, skipping heartbeat"}
        db_session = DBGameSession(
            session_id=session_data.session_id,
            score=session_data.score,
            health=session_data.health,
            level_reached=session_data.level_reached,
            accuracy=session_data.accuracy,
            total_time=session_data.total_time
        )
        db.add(db_session)
        db.commit()
        return {"message": "Partial session saved"}

@app.post("/events/")
def log_event(event: ScenarioEventCreate, db: Session = Depends(get_db)):
    user = db.query(DBUser).filter(DBUser.session_id == event.session_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User/session not found")
    db_event = DBScenarioEvent(
        session_id=event.session_id,
        scenario_id=event.scenario_id,
        action_taken=event.action_taken,
        reaction_time_ms=event.reaction_time_ms,
        hovered_url=event.hovered_url,
        inspected_headers=event.inspected_headers,
        correct=event.correct
    )
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    return {"message": "Scenario event logged"}

# ────────────────────────────────────────────────
# 7 PSYCHOLOGICAL RISK TRAITS ENGINE
# ────────────────────────────────────────────────

def calculate_risk_profile(events: list) -> dict:
    if not events:
        return {"error": "No events found for this session"}

    total = len(events)
    correct_count = sum(1 for e in events if e.correct)
    wrong_count = total - correct_count

    # ── 1. Reaction Time Interpretation ──────────────────
    avg_reaction_ms = sum(e.reaction_time_ms for e in events) / total
    if avg_reaction_ms < 3000:
        reaction_label = "Very Fast (Impulsive Risk)"
    elif avg_reaction_ms < 7000:
        reaction_label = "Fast (Good)"
    elif avg_reaction_ms < 15000:
        reaction_label = "Moderate (Careful)"
    else:
        reaction_label = "Slow (Hesitant)"

    # ── 2. Impulsive Response Tendency ───────────────────
    impulsive_count = sum(1 for e in events if e.reaction_time_ms < 4000)
    impulsive_score = round((impulsive_count / total) * 100)
    impulsive_label = (
        "High" if impulsive_score > 60 else
        "Medium" if impulsive_score > 30 else
        "Low"
    )

    # ── 3. Authority Bias ─────────────────────────────────
    # Scenarios where action was 'report' and they got it wrong
    # (i.e., they trusted authority figures like CEO/HR/bank)
    authority_actions = [e for e in events if e.action_taken in ('legit', 'close', 'delete') and not e.correct]
    authority_score = round((len(authority_actions) / max(wrong_count, 1)) * 100)
    authority_label = (
        "High — You trust authority figures too easily" if authority_score > 60 else
        "Medium — Some susceptibility to authority" if authority_score > 30 else
        "Low — Good skepticism of authority claims"
    )

    # ── 4. Urgency Sensitivity ────────────────────────────
    # Wrong answers given very quickly = reacted to urgency without thinking
    urgency_events = [e for e in events if e.reaction_time_ms < 5000 and not e.correct]
    urgency_score = round((len(urgency_events) / max(wrong_count, 1)) * 100)
    urgency_label = (
        "High — Urgency pressure bypasses your judgment" if urgency_score > 60 else
        "Medium — Sometimes rushed by deadlines" if urgency_score > 30 else
        "Low — You stay calm under time pressure"
    )

    # ── 5. Attention Weakness ─────────────────────────────
    # Did not hover URL and got it wrong = missed visual clues
    attention_events = [e for e in events if not e.hovered_url and not e.correct]
    attention_score = round((len(attention_events) / max(wrong_count, 1)) * 100)
    attention_label = (
        "High — You miss subtle URL/domain tricks" if attention_score > 60 else
        "Medium — Sometimes overlook visual details" if attention_score > 30 else
        "Low — Good attention to visual details"
    )

    # ── 6. Decision Path Analysis ─────────────────────────
    used_tools = sum(1 for e in events if e.hovered_url or e.inspected_headers)
    tool_usage_rate = round((used_tools / total) * 100)
    tool_label = (
        "Excellent — You use inspection tools regularly" if tool_usage_rate > 60 else
        "Moderate — You sometimes verify before deciding" if tool_usage_rate > 30 else
        "Poor — You rarely inspect before deciding"
    )

    # ── 7. Vulnerability Classification ──────────────────
    if impulsive_score > 60:
        profile = "Impulsive Clicker"
        profile_desc = "You make decisions too quickly without analyzing details. Slow down and inspect before acting."
        risk_color = "red"
    elif authority_score > 60:
        profile = "Authority Follower"
        profile_desc = "You tend to trust messages from authority figures (CEO, bank, govt) without verification."
        risk_color = "orange"
    elif urgency_score > 60:
        profile = "Urgency Reactor"
        profile_desc = "Time pressure and deadline threats cause you to bypass your better judgment."
        risk_color = "orange"
    elif attention_score > 60:
        profile = "Inattentive Reader"
        profile_desc = "You miss subtle clues like typosquatted domains. Train yourself to read URLs carefully."
        risk_color = "yellow"
    elif tool_usage_rate < 20 and wrong_count > 2:
        profile = "Blind Decision Maker"
        profile_desc = "You rarely use available inspection tools before deciding. Hover links, check headers."
        risk_color = "yellow"
    else:
        profile = "Careful Analyst"
        profile_desc = "You demonstrate strong cybersecurity awareness. Keep training to maintain this level."
        risk_color = "green"

    # Overall risk score (0-100, lower is safer)
    risk_score = min(100, round(
        (impulsive_score * 0.25) +
        (authority_score * 0.20) +
        (urgency_score * 0.20) +
        (attention_score * 0.20) +
        ((100 - tool_usage_rate) * 0.15)
    ))

    return {
        "total_scenarios": total,
        "correct": correct_count,
        "wrong": wrong_count,
        "accuracy_pct": round((correct_count / total) * 100),

        "reaction_time": {
            "avg_ms": round(avg_reaction_ms),
            "label": reaction_label
        },
        "impulsive_tendency": {
            "score": impulsive_score,
            "label": impulsive_label
        },
        "authority_bias": {
            "score": authority_score,
            "label": authority_label
        },
        "urgency_sensitivity": {
            "score": urgency_score,
            "label": urgency_label
        },
        "attention_weakness": {
            "score": attention_score,
            "label": attention_label
        },
        "decision_path": {
            "tool_usage_pct": tool_usage_rate,
            "label": tool_label
        },
        "vulnerability_profile": {
            "type": profile,
            "description": profile_desc,
            "risk_color": risk_color,
            "overall_risk_score": risk_score
        }
    }

@app.get("/risk_profile/{session_id}")
def get_risk_profile(session_id: str, db: Session = Depends(get_db)):
    user = db.query(DBUser).filter(DBUser.session_id == session_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    events = db.query(DBScenarioEvent).filter(
        DBScenarioEvent.session_id == session_id
    ).all()

    if not events:
        raise HTTPException(status_code=404, detail="No events found for this session")

    profile = calculate_risk_profile(events)
    profile["player_name"] = user.name
    profile["session_id"] = session_id

    return profile

# ────────────────────────────────────────────────
# Leaderboard
# ────────────────────────────────────────────────

@app.get("/leaderboard/")
def get_leaderboard(top: Optional[int] = 10, db: Session = Depends(get_db)):
    top_sessions = (
        db.query(DBGameSession)
        .order_by(DBGameSession.score.desc())
        .limit(top)
        .all()
    )
    result = []
    for s in top_sessions:
        user = db.query(DBUser).filter(DBUser.session_id == s.session_id).first()
        name = user.name if user else "Unknown"
        result.append({
            "name": name,
            "score": s.score,
            "accuracy": s.accuracy,
            "level_reached": s.level_reached,
            "total_time": s.total_time
        })
    return result

# ────────────────────────────────────────────────
# Admin — all users + their risk profiles
# ────────────────────────────────────────────────

@app.get("/admin/users/")
def admin_get_all_users(db: Session = Depends(get_db)):
    users = db.query(DBUser).all()
    result = []
    for u in users:
        events = db.query(DBScenarioEvent).filter(
            DBScenarioEvent.session_id == u.session_id
        ).all()
        session = db.query(DBGameSession).filter(
            DBGameSession.session_id == u.session_id
        ).first()
        profile = calculate_risk_profile(events) if events else {}
        result.append({
            "name": u.name,
            "session_id": u.session_id,
            "timestamp": u.timestamp,
            "score": session.score if session else 0,
            "accuracy": session.accuracy if session else 0,
            "level_reached": session.level_reached if session else "N/A",
            "vulnerability_profile": profile.get("vulnerability_profile", {}),
            "overall_risk_score": profile.get("vulnerability_profile", {}).get("overall_risk_score", 0)
        })
    # Sort by risk score descending (most vulnerable first)
    result.sort(key=lambda x: x["overall_risk_score"], reverse=True)
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True, log_level="info")