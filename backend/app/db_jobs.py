# db_jobs.py
import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DB_PATH = Path(os.getenv("JOBS_DB_PATH", "/app/storage/db/jobs_db.sqlite"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"
engine_jobs = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionJobs = sessionmaker(autocommit=False, autoflush=False, bind=engine_jobs)
BaseJobs = declarative_base()

def get_jobs_db():
    db = SessionJobs()
    try:
        yield db
    finally:
        db.close()
