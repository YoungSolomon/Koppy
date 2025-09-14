from sqlalchemy import Column, String, Integer, Text, JSON, DateTime, ForeignKey
from sqlalchemy.sql import func
from .db_jobs import BaseJobs

class Job(BaseJobs):
    __tablename__ = "jobs"
    id = Column(String, primary_key=True)
    user_id = Column(String)                # "demo" for now
    status = Column(String, default="queued")
    progress = Column(Integer, default=0)
    payload = Column(JSON)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Chunk(BaseJobs):
    __tablename__ = "chunks"
    id = Column(String, primary_key=True)
    job_id = Column(String, ForeignKey("jobs.id"))
    section = Column(String)
    text = Column(Text)
    skills = Column(JSON)

class RetrievalHit(BaseJobs):
    __tablename__ = "retrieval_hits"
    id = Column(String, primary_key=True)
    job_id = Column(String, ForeignKey("jobs.id"))
    section = Column(String)
    chunk_id = Column(String)
    score = Column(Integer)
    text = Column(Text)

class LlmCall(BaseJobs):
    __tablename__ = "llm_calls"
    id = Column(String, primary_key=True)
    job_id = Column(String, ForeignKey("jobs.id"))
    model = Column(String)
    temperature = Column(Integer)
    prompt = Column(Text)
    output = Column(JSON)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

class Artifact(BaseJobs):
    __tablename__ = "artifacts"
    id = Column(String, primary_key=True)
    job_id = Column(String, ForeignKey("jobs.id"))
    filename = Column(String)
    path = Column(Text)
    mime = Column(String)
    created_at = Column(DateTime, server_default=func.now())
