import os, time, secrets, mimetypes
from pathlib import Path
from typing import Dict, List

ARTIFACT_ROOT = Path("storage/user_data/artifacts")
ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)

# in-memory token map (for dev); you can move this to DB/Redis later
TOKENS: Dict[str, dict] = {}

def job_dir(job_id: str) -> Path:
    p = ARTIFACT_ROOT / job_id
    p.mkdir(parents=True, exist_ok=True)
    return p

def save_bytes(job_id: str, filename: str, data: bytes, mime: str) -> str:
    p = job_dir(job_id) / filename
    p.write_bytes(data)
    return str(p)

def save_text(job_id: str, filename: str, text: str, mime: str) -> str:
    p = job_dir(job_id) / filename
    p.write_text(text, encoding="utf-8")
    return str(p)

def sign_paths(paths: List[str], ttl_seconds: int = 3600) -> dict:
    token = secrets.token_hex(8)
    TOKENS[token] = {
        "exp": time.time() + ttl_seconds,
        "files": {os.path.basename(p): p for p in paths}
    }
    # map basename -> /dl/{token}/{basename}
    return {os.path.basename(p): f"/dl/{token}/{os.path.basename(p)}" for p in paths}

def resolve_signed(token: str, basename: str):
    rec = TOKENS.get(token)
    if not rec or time.time() > rec["exp"]:
        return None, None
    path = rec["files"].get(basename)
    if not path or not os.path.exists(path):
        return None, None
    mime, _ = mimetypes.guess_type(path)
    # override for tex
    if basename.endswith(".tex"):
        mime = "text/x-tex"
    return path, mime or "application/octet-stream"
