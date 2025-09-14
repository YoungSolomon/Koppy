from dotenv import load_dotenv
load_dotenv()

from .embedder import canonicalize_master
from .retriever import retrieve_by_section
from .prompt_engine import make_plan
from .generator import call_llm
from .render import render_pdf, render_tex  # renamed functions
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel
from uuid import uuid4
import threading
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from .db_user import BaseUser, engine_user, SessionUser
from .db_jobs import BaseJobs, engine_jobs, SessionJobs, get_jobs_db
from .models_user import User, MasterResume, TailoredResume
from .models_jobs import Job, Artifact, Chunk, RetrievalHit, LlmCall
from .latex_renderer import build_tex, try_compile, OUT_ROOT
from .store import save_bytes, save_text, sign_paths, resolve_signed

app = FastAPI(title="ResumeGen Backend — E2E MVP")

# create tables once
BaseUser.metadata.create_all(bind=engine_user)
BaseJobs.metadata.create_all(bind=engine_jobs)

# CORS for dev: lock down later if you want
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TailorReq(BaseModel):
    masterText: str | None = None
    jobDescription: str | None = None
    template: str | None = "jake"
    role: str | None = None
    userId: str | None = "demo"
    jobTitle: str | None = None
    company: str | None = None

def run_job(job_id: str, payload: Dict[str, Any]) -> None:
    jobs = SessionJobs(); users = SessionUser()
    try:
        job: Job | None = jobs.get(Job, job_id)
        if not job: return

        # 1) parsing / chunking
        job.status, job.progress = "parsing", 20; jobs.commit()
        master = (payload.get("masterText") or "").strip()
        jd = (payload.get("jobDescription") or "").strip()
        user_id = payload.get("userId") or "demo"

        # ensure user exists + upsert master
        if not users.get(User, user_id):
            users.add(User(id=user_id, email=None)); users.commit()
        # keep last master around (simple upsert)
        mr = users.query(MasterResume).filter(MasterResume.user_id==user_id).first()
        if not mr:
            users.add(MasterResume(id=str(uuid4()), user_id=user_id, text=master)); users.commit()
        else:
            mr.text = master; users.commit()

        from .embedder import canonicalize_master
        chunks = canonicalize_master(master)
        # persist chunks (telemetry)
        for i, c in enumerate(chunks):
            jobs.add(Chunk(id=f"{job_id}:{i}", job_id=job_id, section=c["section"], text=c["text"], skills=c["skills"]))
        jobs.commit()

        # 2) retrieval
        job.status, job.progress = "retrieving", 45; jobs.commit()
        from .retriever import retrieve_by_section
        budgets = {"education": 3, "experience": 10, "projects": 8, "awards": 4, "other": 6}
        sources = retrieve_by_section(jd, chunks, budgets)
        # store retrieval hits
        for sec, lst in sources.items():
            for k, h in enumerate(lst):
                jobs.add(RetrievalHit(id=f"{job_id}:{sec}:{k}", job_id=job_id, section=sec, chunk_id=h["id"], score=int(h["score"]*1000), text=h["text"]))
        jobs.commit()

        # 3) LLM plan + generation
        job.status, job.progress = "generating", 70; jobs.commit()
        from .prompt_engine import make_plan
        from .generator import call_llm
        plan = make_plan()
        resume_json = call_llm(jd, plan, sources)

        # --- Normalize projects vs experience: move "personal projects" from experience -> projects
        exp = resume_json.get("experience", []) or []
        projs = resume_json.get("projects", []) or []

        normalized_exp = []
        for x in exp:
            company = (x.get("company") or "").strip().lower()
            role = (x.get("role") or "").strip().lower()
            looks_like_project = (
                company in {"personal projects", "projects", "side projects"} or
                "project" in company or
                "project" in role
            )
            if looks_like_project:
                projs.append({
                    "role": x.get("company") or x.get("role") or "Project",
                    "dates": " — ".join([v for v in [x.get("start"), x.get("end")] if v]),
                    "location": x.get("location"),
                    "bullets": x.get("bullets", [])[:4],
                })
            else:
                normalized_exp.append(x)

        resume_json["experience"] = normalized_exp
        resume_json["projects"] = projs

        # capture LLM output (for debugging/tuning)
        jobs.add(LlmCall(id=str(uuid4()), job_id=job_id, model="gpt-4o-mini", temperature=0.2, prompt="(see server logs)", output=resume_json))
        jobs.commit()

        # 4) render Jake LaTeX and try compile
        job.status, job.progress = "rendering", 90; jobs.commit()
        header = resume_json.get("header", {"name":"Your Name"})
        tex_str = build_tex(resume_json)  # None = default
        job_dir = OUT_ROOT / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        tex_path = job_dir / "resume.tex"
        tex_path.write_text(tex_str, encoding="utf-8")

        pdf_path = try_compile(tex_str, job_dir)
        if pdf_path is None:
            # your existing fallback inline preview:
            from .render import render_pdf  # or fake_render.render_pdf
            pdf_bytes = render_pdf(resume_json)
            pdf_path = job_dir / "resume.pdf"
            pdf_path.write_bytes(pdf_bytes)

        # 5) artifacts (jobs DB)
        jobs.add(Artifact(id=str(uuid4()), job_id=job_id, filename="resume.tex", path=str(tex_path), mime="text/x-tex"))
        if pdf_path:
            jobs.add(Artifact(id=str(uuid4()), job_id=job_id, filename="resume.pdf", path=str(pdf_path), mime="application/pdf"))
        jobs.commit()

        # 6) final record (user DB)
        tr = TailoredResume(
            id=job_id, user_id=user_id,
            job_title=payload.get("jobTitle"), company=payload.get("company"),
            job_description=jd, resume_json=resume_json,
            tex_path=str(tex_path),
            pdf_path=str(pdf_path) if pdf_path else None
        )
        users.add(tr); users.commit()

        job.status, job.progress = "complete", 100; jobs.commit()
    finally:
        jobs.close(); users.close()

@app.get("/api/health")
def health():
    return {"ok": True}

from sqlalchemy.orm import Session

@app.post("/api/resumes/tailored")
def create_job(req: TailorReq, db: Session = Depends(get_jobs_db)):
    job_id = str(uuid4())
    job = Job(id=job_id, status="parsing", progress=10, payload=req.model_dump())
    db.add(job)
    db.commit()

    threading.Thread(target=run_job, args=(job_id, req.model_dump()), daemon=True).start()
    return {"jobId": job_id, "status": "queued"}

@app.get("/api/jobs/{job_id}")
def job_status(job_id: str, db: Session = Depends(get_jobs_db)):
    job: Job | None = db.get(Job, job_id)
    if not job:
        return {"status": "unknown", "progress": 0}

    links = None
    if job.status == "complete":
        arts = db.query(Artifact).filter(Artifact.job_id == job_id).all()
        paths = [a.path for a in arts]
        links = sign_paths(paths) if paths else None

    return {"status": job.status, "progress": job.progress, "links": links}

@app.get("/dl/{token}/{basename}")
def download(token: str, basename: str, mode: str = "inline"):
    """
    mode=inline   -> Content-Disposition: inline (renders in iframe)
    mode=download -> Content-Disposition: attachment (downloads)
    """
    path, mime = resolve_signed(token, basename)
    if not path:
        return PlainTextResponse("Link expired or file not found.", status_code=404)

    disp = "inline" if mode == "inline" else "attachment"
    headers = {
        "Content-Disposition": f'{disp}; filename="{basename}"',
        # allow rendering in an iframe from http://localhost:3000
        "Cross-Origin-Resource-Policy": "cross-origin",
        "Cache-Control": "no-store",
    }
    return FileResponse(path, media_type=mime, headers=headers)
