# app/generator.py
from __future__ import annotations
import os, json, re
from typing import Dict, Any, List, Optional
import numpy as np
from pydantic import BaseModel, Field, ValidationError

from .embedder import embed_texts
from .skills_normalizer import normalize as normalize_skills
from .prompt_engine import make_plan, planner_prompt, writer_prompt

_USE_OPENAI = bool(os.getenv("OPENAI_API_KEY"))
if _USE_OPENAI:
    from openai import OpenAI
    _client = OpenAI()

# --------- Schemas (liberal: all fields optional) ----------
class BulletItem(BaseModel):
    company: Optional[str] = None
    role: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    location: Optional[str] = None
    meta: Optional[str] = None
    bullets: List[str] = Field(default_factory=list, max_items=5)

class EducationItem(BaseModel):
    school: Optional[str] = None
    degree: Optional[str] = None
    dates: Optional[str] = None
    location: Optional[str] = None
    bullets: List[str] = Field(default_factory=list, max_items=3)

class ResumeOut(BaseModel):
    header: Dict[str, Any] = Field(default_factory=dict)
    education: List[EducationItem] = Field(default_factory=list)
    experience: List[BulletItem] = Field(default_factory=list)
    projects: List[BulletItem] = Field(default_factory=list)
    awards: List[str] = Field(default_factory=list)
    skills: Dict[str, Any] = Field(default_factory=dict)

# --------- Utilities ----------
_MONTHS = {
    "jan": "Jan", "feb": "Feb", "mar": "Mar", "apr": "Apr", "may": "May",
    "jun": "Jun", "jul": "Jul", "aug": "Aug", "sep": "Sep", "oct": "Oct",
    "nov": "Nov", "dec": "Dec"
}
_SEASON_MAP = {"spring":"Mar", "summer":"Jun", "fall":"Sep", "autumn":"Sep", "winter":"Jan"}

def pretty_month(m: str) -> str:
    s = m.lower().strip()[:3]
    return _MONTHS.get(s, m)

def normalize_date_token(tok: str) -> str:
    t = tok.strip()
    low = t.lower()
    if low in _SEASON_MAP:  # "summer"
        return _SEASON_MAP[low]
    # "2024" is okay
    if re.fullmatch(r"\d{4}", t):
        return t
    # "2024-05" -> "May 2024"
    m = re.match(r"(\d{4})[-/](\d{1,2})", t)
    if m:
        y, mo = m.groups()
        mo = pretty_month(["","Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][int(mo)])
        return f"{mo} {y}"
    # "May" ok / "may" -> "May"
    if t.lower()[:3] in _MONTHS:
        return pretty_month(t)
    return t

_VERBS = ("Built","Designed","Optimized","Reduced","Implemented","Shipped","Created","Improved","Automated")
def validate_bullet(b: str, source_union: str, max_words: int = 22) -> bool:
    if not b or not b.strip(): return False
    if len(b.split()) > max_words: return False
    if not b.startswith(_VERBS): return False
    # numbers must come from source
    for n in re.findall(r"\b\d+%?\b", b):
        if n not in source_union:
            return False
    return True

def score_bullet(b: str, jd_vec: np.ndarray, emb_model=None, allowed_tools: List[str] = []) -> float:
    v = embed_texts([b])[0]
    base = float(np.dot(jd_vec, v))
    has_num = 1.0 if re.search(r"\b\d+%?\b", b) else 0.0
    has_tool = 1.0 if any(t in b.lower() for t in allowed_tools) else 0.0
    length_pen = -0.3 if len(b.split()) > 22 else 0.0
    return 0.7*base + 0.2*has_num + 0.2*has_tool + length_pen

# --------- LLM wrappers ----------
def _chat_json(system: str, user: str, temperature: float = 0.2) -> Dict[str, Any]:
    if not _USE_OPENAI:
        return {}
    resp = _client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
        temperature=temperature,
        response_format={"type":"json_object"},
    )
    return json.loads(resp.choices[0].message.content)

_SYSTEM = (
    "You are a precise resume assistant. Use ONLY user-provided facts. "
    "Never fabricate employers, dates, or metrics. JSON output only."
)

# --------- Public API called by api.run_job ----------
def call_llm(jd: str, plan: Dict[str, Any], sources: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    # 1) Planner pass
    outline: Dict[str, Any]
    if _USE_OPENAI:
        outline = _chat_json(_SYSTEM, planner_prompt(jd, sources, plan)) or {}
    else:
        # deterministic outline from sources (fallback)
        outline = {
            "experience": [{"company": s.get("id","").split(":")[0].title(), "role":"", "start":"", "end":"", "location":""}
                           for s in sources.get("experience", [])[:plan["items_per_section"].get("experience", 3)]],
            "projects": [{"role":"Project", "dates":"", "location":"", "meta":""}
                         for _ in sources.get("projects", [])[:plan["items_per_section"].get("projects", 2)]],
            "education": [{"school":"", "degree":"", "dates":"", "location":""}
                          for _ in sources.get("education", [])[:plan["items_per_section"].get("education", 1)]],
        }

    # 2) Writer pass per item
    jd_vec = embed_texts([jd])[0]
    result = {
        "header": {"name": "Your Name"},
        "education": [],
        "experience": [],
        "projects": [],
        "awards": [],
        "skills": {},
    }

    # Precompute union of source text for numeric validation
    union_by_sec = {sec: " ".join(s["text"] for s in lst) for sec, lst in sources.items()}

    # Experience
    for item in outline.get("experience", [])[: plan["items_per_section"].get("experience", 3)]:
        # Top retrieved for experience
        snips = [s["text"] for s in sources.get("experience", [])[:5]]
        js = _chat_json(_SYSTEM, writer_prompt(jd, item, snips, plan)) if _USE_OPENAI else {"bullets": [snips[0][:140]] if snips else []}
        cands = js.get("bullets", [])[: plan["bullets_per_item"].get("experience", 3)]
        # validate + score
        ok = [(b, score_bullet(b, jd_vec, allowed_tools=[])) for b in cands if validate_bullet(b, union_by_sec.get("experience",""))]
        ok.sort(key=lambda x: x[1], reverse=True)
        result["experience"].append(BulletItem(**item, bullets=[b for b, _ in ok]).model_dump())

    # Projects
    for item in outline.get("projects", [])[: plan["items_per_section"].get("projects", 2)]:
        snips = [s["text"] for s in sources.get("projects", [])[:5]]
        js = _chat_json(_SYSTEM, writer_prompt(jd, item, snips, plan)) if _USE_OPENAI else {"bullets": [snips[0][:140]] if snips else []}
        cands = js.get("bullets", [])[: plan["bullets_per_item"].get("projects", 3)]
        ok = [(b, score_bullet(b, jd_vec, allowed_tools=[])) for b in cands if validate_bullet(b, union_by_sec.get("projects",""))]
        ok.sort(key=lambda x: x[1], reverse=True)
        result["projects"].append(BulletItem(**item, bullets=[b for b,_ in ok]).model_dump())

    # Education
    for item in outline.get("education", [])[: plan["items_per_section"].get("education", 1)]:
        snips = [s["text"] for s in sources.get("education", [])[:3]]
        js = _chat_json(_SYSTEM, writer_prompt(jd, item, snips, plan)) if _USE_OPENAI else {"bullets": []}
        cands = js.get("bullets", [])[: plan["bullets_per_item"].get("education", 2)]
        # looser checks for education bullets
        clean = []
        for b in cands:
            if not b or not b.strip(): continue
            if len(b.split()) > plan["max_words_per_bullet"]: continue
            clean.append(b)
        result["education"].append(EducationItem(**item, bullets=clean).model_dump())

    # Skills summary (normalize across all retrieved skills tokens)
    # A cheap heuristic: pull tokens from top sources
    tokens = []
    for sec, lst in sources.items():
        for s in lst[:5]:
            tokens.extend(s.get("skills", []))
    normalized = normalize_skills(tokens)
    if normalized:
        # Render buckets to a single summary line (your Jinja can also render multi-line if you prefer)
        parts = []
        for bucket, vals in normalized.items():
            parts.append(f"\\textbf{{{bucket}}}: " + ", ".join(vals))
        result["skills"] = {"summary": " \\\\ ".join(parts)}  # double-backslash for LaTeX line breaks
    else:
        result["skills"] = {"summary": ""}

    # Minimal header default
    result["header"].setdefault("name", "Candidate")
    try:
        return ResumeOut.model_validate(result).model_dump()
    except ValidationError:
        # in worst case return whatever we have; your renderer is defensive
        return result
