from sqlalchemy import Column, String, Text, JSON, DateTime, ForeignKey
from sqlalchemy.sql import func
from .db_user import BaseUser

class User(BaseUser):
    __tablename__ = "users"
    id = Column(String, primary_key=True)              # "demo" for now
    email = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

class MasterResume(BaseUser):
    __tablename__ = "master_resumes"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"))
    text = Column(Text)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class TailoredResume(BaseUser):
    __tablename__ = "tailored_resumes"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"))
    job_title = Column(String, nullable=True)
    company = Column(String, nullable=True)
    job_description = Column(Text)
    resume_json = Column(JSON)                          # final structured JSON we render
    tex_path = Column(Text, nullable=True)
    pdf_path = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
