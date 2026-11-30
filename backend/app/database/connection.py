
import os
import socket
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Load environment variables from the project root .env file
PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../")
)

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not configured in .env")

if DATABASE_URL.startswith("postgresql"):
    try:
        socket.create_connection(("localhost", 5432), timeout=1).close()
    except OSError:
        fallback_database = os.getenv("DEV_DATABASE_URL")
        if not fallback_database:
            fallback_file = Path(__file__).resolve().parents[2] / "vyapaar_sathi.db"
            fallback_database = f"sqlite:///{fallback_file.as_posix()}"
        DATABASE_URL = fallback_database
        print(
            "PostgreSQL is unavailable on localhost:5432; "
            f"using local development database {fallback_database}"
        )

# Create database engine
engine_kwargs = {"pool_pre_ping": True, "echo": False}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)

# Create database sessions
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)

# Base class for SQLAlchemy models
class Base(DeclarativeBase):
    pass


# Dependency for FastAPI routes
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
