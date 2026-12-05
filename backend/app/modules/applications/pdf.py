"""Rendu PDF du CV adapté et de la lettre (police Carlito, compatible ATS : texte sélectionnable, une colonne)."""
from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

from app.modules.profile.service import FullProfile

FONTS = Path(__file__).resolve().parents[2] / "data" / "fonts"
INK = (23, 27, 44)
MUTED = (96, 101, 122)
ACCENT = (52, 70, 200)  # bleu Majorelle de l'interface
LEVEL_LABEL = {
    "fr": {"natif": "langue maternelle", "native": "langue maternelle"},
    "en": {"natif": "native", "native": "native"},
}
HEADINGS = {
    "fr": {"summary": "Profil", "skills": "Compétences", "experience": "Expérience professionnelle",
           "education": "Formation", "certificates": "Certifications", "languages": "Langues"},
    "en": {"summary": "Profile", "skills": "Skills", "experience": "Experience",
           "education": "Education", "certificates": "Certifications", "languages": "Languages"},
}


class _Doc(FPDF):
    def __init__(self):
        super().__init__(format="A4")
        self.add_font("Carlito", "", str(FONTS / "Carlito-Regular.ttf"))
        self.add_font("Carlito", "B", str(FONTS / "Carlito-Bold.ttf"))
        self.add_font("Carlito", "I", str(FONTS / "Carlito-Italic.ttf"))
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=16)
        self.add_page()

    def text(self, txt: str, size: float = 10.5, style: str = "", color=INK, h: float = 5.2, align="L"):
        self.set_font("Carlito", style, size)
        self.set_text_color(*color)
        self.multi_cell(0, h, txt, align=align, new_x="LMARGIN", new_y="NEXT")

    def heading(self, txt: str):
        self.ln(3.5)
        self.set_font("Carlito", "B", 11.5)
        self.set_text_color(*ACCENT)
        self.cell(0, 6, txt, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.3)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)

    def row(self, left: str, right: str, style: str = "B", size: float = 10.5):
        """Ligne avec titre à gauche et période alignée à droite."""
        self.set_font("Carlito", "", 9.5)
        right_w = self.get_string_width(right) + 2 if right else 0
        y = self.get_y()
        if right:
            self.set_text_color(*MUTED)
            self.set_xy(self.w - self.r_margin - right_w, y)
            self.cell(right_w, 5.4, right, align="R")
            self.set_xy(self.l_margin, y)
        self.set_font("Carlito", style, size)
        self.set_text_color(*INK)
        self.multi_cell(self.w - self.l_margin - self.r_margin - right_w - 2, 5.4, left,
                        new_x="LMARGIN", new_y="NEXT")


def _contact_line(fp: FullProfile) -> str:
    p = fp.profile
    city = ", ".join(x for x in [p.city, p.country] if x)
    return "  |  ".join(x for x in [p.email, p.phone, city, p.linkedin_url, p.portfolio_url] if x)


def render_cv(fp: FullProfile, cv: dict, lang: str = "fr") -> bytes:
    h = HEADINGS[lang]
    doc = _Doc()
    name = " ".join(x for x in [fp.profile.first_name, fp.profile.last_name] if x) or "CV"
    doc.text(name, size=22, style="B", h=9)
    if cv.get("headline"):
        doc.text(cv["headline"], size=12.5, color=ACCENT, h=6.5)
    doc.text(_contact_line(fp), size=9.5, color=MUTED, h=5)

    if cv.get("summary"):
        doc.heading(h["summary"])
        doc.text(cv["summary"])
    if cv.get("skills"):
        doc.heading(h["skills"])
        doc.text("  ·  ".join(cv["skills"]))
    if cv.get("experiences"):
        doc.heading(h["experience"])
        for e in cv["experiences"]:
            title = e["title"] + (f" — {e['company']}" if e.get("company") else "")
            doc.row(title, e.get("period", ""))
            if e.get("location"):
                doc.text(e["location"], size=9.5, color=MUTED, h=4.6)
            for b in e.get("bullets") or []:
                doc.set_x(doc.l_margin + 3)
                doc.set_font("Carlito", "", 10.5)
                doc.set_text_color(*INK)
                doc.multi_cell(0, 5.1, f"•  {b}", new_x="LMARGIN", new_y="NEXT")
            doc.ln(1.8)
    if cv.get("education"):
        doc.heading(h["education"])
        for e in cv["education"]:
            doc.row(e.get("degree") or e["school"], e.get("period", ""))
            sub = ", ".join(x for x in [e["school"] if e.get("degree") else "", e.get("grade", "")] if x)
            if sub:
                doc.text(sub, size=10, color=MUTED, h=4.8)
            doc.ln(1.2)
    if cv.get("certificates"):
        doc.heading(h["certificates"])
        for c in cv["certificates"]:
            doc.row(c["name"] + (f" — {c['issuer']}" if c.get("issuer") else ""), c.get("date", ""), style="")
    langs = cv.get("languages") or []
    if langs:
        doc.heading(h["languages"])
        doc.text("  ·  ".join(
            f"{lg.get('name')} ({LEVEL_LABEL[lang].get(str(lg.get('level', '')).lower(), lg.get('level'))})"
            if lg.get("level") else str(lg.get("name")) for lg in langs))
    return bytes(doc.output())


def render_letter(fp: FullProfile, letter: str, company: str, place_date: str) -> bytes:
    doc = _Doc()
    p = fp.profile
    name = " ".join(x for x in [p.first_name, p.last_name] if x)
    for line in [name, ", ".join(x for x in [p.city, p.country] if x), p.email, p.phone]:
        if line:
            doc.text(line, size=10.5, h=5)
    doc.ln(6)
    if company:
        doc.text(company, style="B", align="R")
    doc.text(place_date, color=MUTED, align="R")
    doc.ln(10)
    for para in letter.split("\n\n"):
        doc.text(para.strip(), size=11, h=5.8, align="J" if len(para) > 120 else "L")
        doc.ln(3.5)
    return bytes(doc.output())
