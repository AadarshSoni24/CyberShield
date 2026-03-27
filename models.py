from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    session_id = Column(String, unique=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

    game_sessions = relationship("GameSession", back_populates="user")
    scenario_events = relationship("ScenarioEvent", back_populates="user")

class GameSession(Base):
    __tablename__ = "game_sessions"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("users.session_id"))
    score = Column(Integer)
    health = Column(Integer)
    level_reached = Column(String)
    accuracy = Column(Float)
    total_time = Column(Integer)  # in seconds

    user = relationship("User", back_populates="game_sessions")

class ScenarioEvent(Base):
    __tablename__ = "scenario_events"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("users.session_id"))
    scenario_id = Column(Integer)
    action_taken = Column(String)  # e.g., "report", "approve"
    reaction_time_ms = Column(Integer)
    hovered_url = Column(Boolean)
    inspected_headers = Column(Boolean)
    correct = Column(Boolean)

    user = relationship("User", back_populates="scenario_events")