# backend/app/latex_renderer.py
import os, shutil, subprocess, tempfile, traceback
from pathlib import Path
from typing import Dict, Any, Optional, List
from jinja2 import Environment, FileSystemLoader, StrictUndefined

# ----- stable paths -----
APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
PROJECT_DIR = BACKEND_DIR.parent

TEMPLATE_DIRS: List[Path] = [
    BACKEND_DIR / "latex_template",
    PROJECT_DIR / "latex_template",
]

DEFAULT_TEMPLATE_NAME = "jinja_jakes_template.tex"

OUT_ROOT = BACKEND_DIR / "storage" / "user_data" / "artifacts"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


# ----------- helpers -----------
def _jinja_env() -> Environment:
    """Set up Jinja environment with LaTeX-safe filters."""
    env = Environment(
        loader=FileSystemLoader([str(p) for p in TEMPLATE_DIRS]),
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        undefined=StrictUndefined,
        comment_start_string="/*",
        comment_end_string="*/",
    )
    env.filters["texescape"] = _texescape
    return env


def _texescape(s: Optional[str]) -> str:
    """Escape LaTeX special chars."""
    if not s:
        return ""
    return (
        s.replace("\\", "\\textbackslash{}")
        .replace("&", "\\&")
        .replace("%", "\\%")
        .replace("$", "\\$")
        .replace("#", "\\#")
        .replace("_", "\\_")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("~", "\\textasciitilde{}")
        .replace("^", "\\textasciicircum{}")
    )


def _find_template_path() -> Path:
    for d in TEMPLATE_DIRS:
        p = d / DEFAULT_TEMPLATE_NAME
        if p.exists():
            return p
    raise FileNotFoundError(
        f"Could not find template '{DEFAULT_TEMPLATE_NAME}' in any of:\n"
        + "\n".join(f" - {d}" for d in TEMPLATE_DIRS)
    )


def _norm_dict(d, keys_defaults):
    for k, v in keys_defaults.items():
        if isinstance(v, list):
            d.setdefault(k, [])
        elif isinstance(v, str):
            d.setdefault(k, "")
        else:
            d.setdefault(k, v)
    return d


def _normalize_resume_data(data: dict) -> dict:
    """Ensure all sections/fields exist so Jinja never explodes."""
    data = dict(data or {})
    data.setdefault("header", {"name": "Candidate"})
    data.setdefault("education", [])
    data.setdefault("experience", [])
    data.setdefault("projects", [])
    data.setdefault("awards", [])
    data.setdefault("skills", {"summary": ""})

    edu_keys = {"school": "", "degree": "", "dates": "", "location": "", "bullets": []}
    exp_keys = {
        "company": "",
        "role": "",
        "start": "",
        "end": "",
        "dates": "",
        "location": "",
        "bullets": [],
    }
    prj_keys = {"role": "", "dates": "", "location": "", "bullets": []}

    data["education"] = [_norm_dict(dict(e or {}), edu_keys) for e in data["education"]]
    data["experience"] = [_norm_dict(dict(x or {}), exp_keys) for x in data["experience"]]
    data["projects"] = [_norm_dict(dict(p or {}), prj_keys) for p in data["projects"]]

    hdr = dict(data["header"] or {})
    for k in ("name", "phone", "email", "location", "linkedin", "github", "website"):
        hdr.setdefault(k, "")
    data["header"] = hdr

    if not isinstance(data.get("skills"), dict):
        data["skills"] = {"summary": str(data.get("skills") or "")}
    else:
        data["skills"].setdefault("summary", "")

    return data


# ----------- main API -----------
def build_tex(resume: Dict[str, Any]) -> str:
    """Render ONLY Jake's Jinja template (MVP)."""
    _ = _find_template_path()  # check template exists
    data = _normalize_resume_data(resume)

    env = _jinja_env()
    tpl = env.get_template(DEFAULT_TEMPLATE_NAME)
    return tpl.render(**data)


def try_compile(tex_str: str, out_dir: Path, timeout: int = 15) -> Optional[Path]:
    """Compile with Tectonic if available; else return None."""
    bin_path = os.getenv("TECTONIC_BIN") or shutil.which("tectonic")
    if not bin_path:
        print("TECTONIC NOT FOUND, falling back")
        return None

    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpd:
        tex = Path(tmpd) / "resume.tex"
        tex.write_text(tex_str, encoding="utf-8")

        cmd = [
            bin_path,
            tex.name,
            "-o",
            out_dir.as_posix(),
            "--keep-logs",
            "--keep-intermediates",
            "--chatter",
            "minimal",
        ]
        print("TECTONIC CMD:", " ".join(cmd), "cwd=", tmpd)

        try:
            res = subprocess.run(
                cmd,
                cwd=tmpd,
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            print("TECTONIC STDOUT:", res.stdout)
            print("TECTONIC STDERR:", res.stderr)
        except subprocess.TimeoutExpired:
            print(f"TECTONIC TIMEOUT after {timeout} seconds.")
            return None
        except subprocess.CalledProcessError as e:
            print("TECTONIC FAILED (CalledProcessError)")
            print("stdout:", e.stdout)
            print("stderr:", e.stderr)
            traceback.print_exc()
            return None

        pdf = out_dir / "resume.pdf"
        return pdf if pdf.exists() else None


__all__ = ["build_tex", "try_compile", "OUT_ROOT"]
