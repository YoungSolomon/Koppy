# app/prompt_engine.py
from __future__ import annotations
from typing import Dict, Any

def make_plan() -> Dict[str, Any]:
    # budgets per section + style knobs
    return {
        "sections": ["education", "experience", "projects", "skills"],
        "items_per_section": {"experience": 3, "projects": 2, "education": 1},
        "bullets_per_item": {"experience": 3, "projects": 3, "education": 2, "default": 2},
        "max_words_per_bullet": 22,
        "style": {
            "verbs": ["Built", "Designed", "Optimized", "Reduced", "Implemented", "Shipped"],
            "avoid": ["helped", "responsible for", "worked on", "participated"],
            "put_numbers_early": True,
        }
    }

def planner_prompt(jd: str, sources: Dict[str, Any], plan: Dict[str, Any]) -> str:
    return (
        "You are drafting an outline for a software engineering resume tailored to the JOB DESCRIPTION.\n"
        "Use ONLY facts present in SOURCES. No fabrication of employers, dates, degrees, or metrics.\n"
        "Output JSON with this shape:\n"
        "{\n"
        '  "experience": [{"company": "...", "role": "...", "start": "...", "end": "...", "location": "..."}],\n'
        '  "projects": [{"role": "...", "dates": "...", "location": "", "meta": ""}],\n'
        '  "education": [{"school":"...", "degree":"...", "dates":"...", "location": "..."}]\n'
        "}\n\n"
        f"JOB DESCRIPTION:\n{jd}\n\n"
        f"SOURCES (by section):\n{sources}\n\n"
        "Rules:\n- If a section has no facts, omit it or leave list empty.\n"
        "- Preserve employer/project names and dates exactly as seen in sources.\n"
    )

def writer_prompt(jd: str, outline_item: Dict[str, Any], retrieved_snippets: list[str], plan: Dict[str, Any]) -> str:
    return (
        "Write strong, concise bullets (STAR style) tailored to the JOB DESCRIPTION for this one resume item.\n"
        "Use ONLY the retrieved snippets. Do not invent numbers or tools.\n"
        f"Max {plan['max_words_per_bullet']} words per bullet. Prefer numbers early.\n"
        "Output JSON: {\"bullets\": [\"...\"]} (no markdown).\n\n"
        f"JOB DESCRIPTION:\n{jd}\n\n"
        f"OUTLINE ITEM:\n{outline_item}\n\n"
        "RETRIEVED SNIPPETS:\n- " + "\n- ".join(retrieved_snippets[:5]) + "\n"
    )
