# db_user.py
import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DB_PATH = Path(os.getenv("USER_DB_PATH", "/app/storage/db/user_db.sqlite"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"  # absolute path -> sqlite:////app/...
engine_user = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionUser = sessionmaker(autocommit=False, autoflush=False, bind=engine_user)
BaseUser = declarative_base()

def get_user_db():
    db = SessionUser()
    try:
        yield db
    finally:
        db.close()
