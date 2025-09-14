from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from io import BytesIO
from typing import Dict, Any, List

def _wrap_text(c: canvas.Canvas, text: str, x: float, y: float, max_width: float, leading: float = 14):
    words = text.split()
    line = ""
    while words:
        test = (line + " " + words[0]).strip()
        if c.stringWidth(test, "Helvetica", 10) < max_width:
            line = test
            words.pop(0)
        else:
            c.drawString(x, y, line)
            y -= leading
            line = ""
    if line:
        c.drawString(x, y, line)
        y -= leading
    return y

def render_pdf(resume_json: Dict[str, Any]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    W, H = LETTER
    left = 0.9 * inch
    right = W - 0.9 * inch
    width = right - left
    y = H - 1.0 * inch

    # Header
    hdr = resume_json.get("header", {})
    c.setFont("Helvetica-Bold", 16)
    c.drawString(left, y, hdr.get("name", "Your Name"))
    y -= 16
    c.setFont("Helvetica", 10)
    sub = " • ".join(filter(None, [hdr.get("email"), hdr.get("phone"), hdr.get("location")]))
    c.drawString(left, y, sub)
    y -= 18

    # Experience
    exp = resume_json.get("experience", [])
    if exp:
        c.setFont("Helvetica-Bold", 12); c.drawString(left, y, "Experience"); y -= 14
        c.setFont("Helvetica", 10)
        for item in exp:
            title = f"{item.get('role','')} {(', ' + item.get('company')) if item.get('company') else ''}"
            c.drawString(left, y, title.strip()); y -= 12
            for b in item.get("bullets", [])[:3]:
                c.drawString(left + 12, y, "• ")
                y = _wrap_text(c, b, left + 20, y, width - 28)
            y -= 6
            if y < 1.25*inch:
                c.showPage(); y = H - 1.0*inch; c.setFont("Helvetica", 10)

    # Projects
    proj = resume_json.get("projects", [])
    if proj:
        c.setFont("Helvetica-Bold", 12); c.drawString(left, y, "Projects"); y -= 14
        c.setFont("Helvetica", 10)
        for item in proj:
            title = item.get("role","Project")
            c.drawString(left, y, title); y -= 12
            for b in item.get("bullets", [])[:2]:
                c.drawString(left + 12, y, "• ")
                y = _wrap_text(c, b, left + 20, y, width - 28)
            y -= 6
            if y < 1.25*inch:
                c.showPage(); y = H - 1.0*inch; c.setFont("Helvetica", 10)

    # Skills
    skills = resume_json.get("skills", {}).get("summary", "")
    if skills:
        c.setFont("Helvetica-Bold", 12); c.drawString(left, y, "Skills"); y -= 14
        c.setFont("Helvetica", 10)
        y = _wrap_text(c, skills, left, y, width)

    c.showPage(); c.save()
    return buf.getvalue()

def render_tex(resume_json: Dict[str, Any]) -> str:
    # minimal LaTeX; swap with Jake’s later
    lines: List[str] = []
    lines.append(r"\documentclass[11pt]{article}")
    lines.append(r"\usepackage[margin=1in]{geometry}")
    lines.append(r"\begin{document}")
    hdr = resume_json.get("header", {})
    name = hdr.get("name", "Your Name")
    sub = " \\textperiodcentered{} ".join(filter(None, [hdr.get("email", ""), hdr.get("phone", ""), hdr.get("location", "")]))
    lines.append(fr"\centerline{{\Large \textbf{{{name}}}}}")
    if sub:
        lines.append(fr"\centerline{{\small {sub}}}")
    lines.append(r"\vspace{0.6em}")

    def sec(title: str): lines.extend([r"\vspace{0.3em}", fr"\textbf{{{title}}}\\[-0.4em]"])
    exp = resume_json.get("experience", [])
    if exp:
        sec("Experience"); lines.append(r"\begin{itemize}")
        for item in exp:
            title = f"{item.get('role','')}"
            if item.get('company'):
                title += f", {item['company']}"
            lines.append(fr"\item \textbf{{{title}}}")
            lines.append(r"\begin{itemize}")
            for b in item.get("bullets", [])[:3]:
                lines.append(fr"\item {b}")
            lines.append(r"\end{itemize}")
        lines.append(r"\end{itemize}")

    proj = resume_json.get("projects", [])
    if proj:
        sec("Projects"); lines.append(r"\begin{itemize}")
        for item in proj:
            lines.append(fr"\item \textbf{{{item.get('role','Project')}}}")
            lines.append(r"\begin{itemize}")
            for b in item.get("bullets", [])[:2]:
                lines.append(fr"\item {b}")
            lines.append(r"\end{itemize}")
        lines.append(r"\end{itemize}")

    skills = resume_json.get("skills", {}).get("summary", "")
    if skills:
        sec("Skills")
        lines.append(skills + r"\\")
    lines.append(r"\end{document}")
    return "\n".join(lines)
