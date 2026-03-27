from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base  # Import from models.py

SQLALCHEMY_DATABASE_URL = "sqlite:///./cybershield.db"  # File-based SQLite DB

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)