"""
OrchestraFlow AI - Database Engine
====================================
Uses SQLite by default (zero-config, file-based, perfect for local runs and
portfolio deployment). If DATABASE_URL is set (e.g. Postgres on Render),
that is used instead. The schema is created automatically on startup.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from core.config import settings

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
os.makedirs(DATA_DIR, exist_ok=True)
DEFAULT_SQLITE_URL = f"sqlite:///{os.path.join(DATA_DIR, 'orchestraflow.db')}"

DATABASE_URL = settings.DATABASE_URL or DEFAULT_SQLITE_URL

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def init_db():
    """Create all tables if they do not already exist. Idempotent & safe to
    call on every startup."""
    from core import models  # noqa: F401 ensures models are registered
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
