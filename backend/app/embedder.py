# backend/app/embedder.py
import re
from typing import Dict, Any, List, Optional, Tuple

# --------- small helpers ---------
MONTHS = {
    "january":"Jan","february":"Feb","march":"Mar","april":"Apr","may":"May","june":"Jun",
    "july":"Jul","august":"Aug","september":"Sep","october":"Oct","november":"Nov","december":"Dec"
}
SEASONS = {"spring":"Mar", "summer":"Jun", "fall":"Sep", "autumn":"Sep", "winter":"Jan"}

ROLE_HINTS = [
    "intern","internship","engineer","developer","research assistant",
    "teaching assistant","it support","analyst","scientist","founder"
]
DEGREE_HINTS = [
    "bachelor", "master", "phd", "b.s.", "b.s", "bsc", "m.s.", "msc",
    "ba", "bs", "ms", "m.eng", "b.eng", "minor"
]
EDU_HINTS = ["university","college","institute","school","polytechnic"]

SKILL_LEXICON = {
    "Languages": ["python","java","c++","c","javascript","typescript","go","rust","sql","html","css"],
    "Frameworks": ["flask","django","fastapi","react","node","express","spring","rails",".net"],
    "Databases": ["postgres","mysql","sqlite","mongodb","redis","dynamodb"],
    "Cloud": ["aws","gcp","azure","ec2","s3","lambda","docker","kubernetes"],
    "Tools": ["git","github","gitlab","jira","linux","macos","vim"],
    "ML": ["pandas","numpy","scikit-learn","pytorch","tensorflow","xgboost"],
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\s\-\.]?)?(?:\(?\d{3}\)?[\s\-\.]?)?\d{3}[\s\-\.]?\d{4}")
URL_RE   = re.compile(r"(https?://[^\s]+|[A-Za-z0-9\-.]+\.[a-z]{2,}/[^\s]*)", re.I)

RANGE_SEP = r"(?:–|-|—|to)"
YEAR_RE   = r"(?:20\d{2}|19\d{2})"
MONTH_RE  = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
SEASON_RE = r"(?:Spring|Summer|Fall|Autumn|Winter)"
DATE_TOKEN = rf"(?:{MONTH_RE}\s+{YEAR_RE}|{SEASON_RE}\s+{YEAR_RE}|{YEAR_RE})"

DATE_RANGE_RE = re.compile(
    rf"\b({DATE_TOKEN})\s*(?:{RANGE_SEP})\s*({DATE_TOKEN}|Present|Now)\b", re.I
)
SINGLE_DATE_RE = re.compile(rf"\b{DATE_TOKEN}\b", re.I)

def _lines(txt: str) -> List[str]:
    return [l.strip() for l in (txt or "").splitlines() if l.strip()]

def _lower(s: Optional[str]) -> str:
    return (s or "").lower()

def _titlecase_guess(name: str) -> bool:
    # crude: treat as “company/school-like” if it contains multiple capitalized words
    tokens = [t for t in re.split(r"[\s,]+", name) if t]
    caps = sum(1 for t in tokens if t[:1].isupper())
    return caps >= 2

def _normalize_token_date(tok: str) -> str:
    t = tok.strip()
    m = re.match(rf"({MONTH_RE})\s+({YEAR_RE})", t, re.I)
    if m:
        month, year = m.group(1), m.group(2)
        return f"{MONTHS.get(month.lower(), month[:3])} {year}"
    m = re.match(rf"({SEASON_RE})\s+({YEAR_RE})", t, re.I)
    if m:
        season, year = m.group(1), m.group(2)
        return f"{SEASONS.get(season.lower(),'Jan')} {year}"
    # just a year
    m = re.match(rf"({YEAR_RE})", t)
    if m:
        return m.group(1)
    return tok  # fallback unchanged

def _extract_date_range(text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    m = DATE_RANGE_RE.search(text or "")
    if m:
        start, end = m.group(1), m.group(2)
        return _normalize_token_date(start), _normalize_token_date(end), m.group(0)
    # maybe single date
    m2 = SINGLE_DATE_RE.search(text or "")
    if m2:
        single = _normalize_token_date(m2.group(0))
        return single, None, m2.group(0)
    return None, None, None

def _grab_emails(txt: str) -> List[str]:
    return EMAIL_RE.findall(txt or "")

def _grab_phone(txt: str) -> Optional[str]:
    m = PHONE_RE.search(txt or "")
    return m.group(0) if m else None

def _grab_links(txt: str) -> Dict[str, Optional[str]]:
    urls = URL_RE.findall(txt or "")
    ln = next((u for u in urls if "linkedin" in u.lower()), None)
    gh = next((u for u in urls if "github"   in u.lower()), None)
    site = next((u for u in urls if all(k not in u.lower() for k in ["linkedin","github"])), None)
    return {"linkedin": ln, "github": gh, "website": site}

def _extract_skills(txt: str) -> Dict[str, Any]:
    bag = set()
    buckets = {k: [] for k in SKILL_LEXICON}
    low = _lower(txt)
    for bucket, words in SKILL_LEXICON.items():
        for w in words:
            # word-boundary-ish match
            if re.search(rf"(^|[^\w]){re.escape(w)}(s)?([^\w]|$)", low):
                if w not in buckets[bucket]:
                    buckets[bucket].append(w)
                bag.add(w)
    summary = ", ".join(sorted(bag, key=str.lower))
    return {"buckets": buckets, "summary": summary}

# --------- main: canonicalize ---------
def canonicalize_master(master_text: str) -> Dict[str, Any]:
    text = master_text or ""
    lines = _lines(text)

    # Header
    emails = _grab_emails(text)
    phone  = _grab_phone(text)
    links  = _grab_links(text)

    header = {
        "name": None,               # leave None; UI/LLM can fill or user edits
        "email": emails[0] if emails else None,
        "phone": phone,
        "location": None,
        **links
    }

    # Buckets we’ll fill
    education: List[Dict[str, Any]] = []
    experience: List[Dict[str, Any]] = []
    projects: List[Dict[str, Any]] = []
    awards: List[str] = []

    # Cheap section cues
    section = None
    for ln in lines:
        low = _lower(ln)

        # If a line mentions uni/degree strongly -> education item
        if any(h in low for h in EDU_HINTS) or any(d in low for d in DEGREE_HINTS):
            start, end, span = _extract_date_range(ln)
            item = {
                "school": ln if any(h in low for h in EDU_HINTS) and _titlecase_guess(ln) else None,
                "degree": ln if any(d in low for d in DEGREE_HINTS) else None,
                "dates": f"{start} – {end}" if start and end else (start or None),
                "location": None,
                "bullets": []
            }
            # prune silly overfills
            if item["school"] and len(item["school"]) > 120: item["school"] = None
            if item["degree"] and len(item["degree"]) > 120: item["degree"] = None
            education.append(item)
            section = "education"
            continue

        # Experience: line with a role hint OR looks like a company + date
        if any(r in low for r in ROLE_HINTS) or DATE_RANGE_RE.search(ln):
            start, end, span = _extract_date_range(ln)
            # naive split: left of date = title/company blob
            company_role = ln
            if span and span in ln:
                company_role = ln.replace(span, "").strip(" -–—|•\t")
            item = {
                "company": company_role if _titlecase_guess(company_role) else None,
                "role": company_role if not _titlecase_guess(company_role) else None,
                "start": start, "end": end,
                "location": None,
                "dates": f"{start} – {end}" if start and end else (start or None),
                "bullets": []
            }
            experience.append(item)
            section = "experience"
            continue

        # Projects: cue words
        if any(k in low for k in ["project", "built", "developed", "implemented", "created"]):
            # short title if the line is reasonably compact
            title = None
            if len(ln) <= 80 and _titlecase_guess(ln):
                title = ln
            start, end, span = _extract_date_range(ln)
            projects.append({
                "role": title or None,
                "dates": f"{start} – {end}" if start and end else (start or None),
                "bullets": []
            })
            section = "projects"
            continue

        # Bullets: attach to the last item of the current section
        if section in ("education","experience","projects") and (ln.startswith(("-", "•")) or len(ln) > 0):
            bucket = {"education": education, "experience": experience, "projects": projects}[section]
            if bucket:
                # trim bullet symbol if present
                b = ln.lstrip("-• \t")
                last = bucket[-1]
                last.setdefault("bullets", [])
                if b and b not in last["bullets"]:
                    last["bullets"].append(b)
            continue

        # Awards (very light heuristic)
        if any(k in low for k in ["award","dean's list","scholarship","honor"]):
            awards.append(ln)

    # If nothing was detected, create one generic “projects/experience” from text verbs
    if not experience and not projects:
        verbs = ["built","developed","implemented","designed","shipped","optimized"]
        for ln in lines:
            if any(v in _lower(ln) for v in verbs):
                projects.append({"role": None, "dates": None, "bullets": [ln]})
        if not projects and lines:
            experience.append({"company": None, "role": None, "start": None, "end": None, "location": None, "bullets": lines[:3]})

    # Compact/cleanup: drop totally empty dicts
    def _compact(items: List[Dict[str, Any]], keys: List[str]) -> List[Dict[str, Any]]:
        out = []
        for it in items:
            keep = any((it.get(k) or "").strip() for k in keys) or (it.get("bullets") or [])
            if keep:
                # cap bullets
                if it.get("bullets"):
                    it["bullets"] = [b.strip() for b in it["bullets"] if b.strip()][:5]
                out.append(it)
        return out

    education = _compact(education, ["school","degree","dates","location"])
    experience = _compact(experience, ["company","role","dates","start","end","location"])
    projects   = _compact(projects,   ["role","dates"])

    skills = _extract_skills(text)

    # retrieval chunks (telemetry)
    chunks: List[Dict[str, Any]] = []
    for i, e in enumerate(education):
        chunks.append({"id": f"edu:{i}", "section": "education", "text": " ".join(e.get("bullets", []) or []), "skills": []})
    for i, x in enumerate(experience):
        chunks.append({"id": f"exp:{i}", "section": "experience", "text": " ".join(x.get("bullets", []) or []), "skills": skills["summary"].split(", ") if skills["summary"] else []})
    for i, p in enumerate(projects):
        chunks.append({"id": f"prj:{i}", "section": "projects", "text": " ".join(p.get("bullets", []) or []), "skills": skills["summary"].split(", ") if skills["summary"] else []})

    return {
        "header": header,
        "education": education,
        "experience": experience,
        "projects": projects,
        "awards": awards,
        "skills": skills,
        "chunks": chunks,
    }
