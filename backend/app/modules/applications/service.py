"""Génération du dossier de candidature : CV adapté, lettre de motivation, réponses aux questions fréquentes.

Chaque élément a une version IA (si disponible) et une version par règles, pour que l'app reste utilisable
sans IA. Les FAITS (postes, entreprises, dates, diplômes) viennent toujours de la base, jamais du modèle :
l'IA ne fait que sélectionner, ordonner et reformuler.
"""
from __future__ import annotations

import logging
import re
from datetime import date

from app.modules.ai import llm, prompts
from app.modules.jobs.models import Job
from app.modules.matching.engine import compute_match, owned_and_implied
from app.modules.matching.skills import get_taxonomy, normalize
from app.modules.profile.service import FullProfile

log = logging.getLogger(__name__)

LEVEL_RANK = {"expert": 4, "advanced": 3, "intermediate": 2, "beginner": 1}
MONTHS = {
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}
DEFAULT_QUESTIONS = {
    "fr": ["Pourquoi souhaitez-vous rejoindre notre entreprise ?",
           "Pourquoi êtes-vous le bon profil pour ce poste ?",
           "Parlez-nous d'un projet ou d'une réalisation dont vous êtes fier.",
           "Quelle est votre disponibilité ?"],
    "en": ["Why do you want to join our company?",
           "Why are you a good fit for this role?",
           "Tell us about a project or achievement you are proud of.",
           "When can you start?"],
}


# --- Utilitaires ----------------------------------------------------------------
def detect_language(text: str) -> str:
    words = re.findall(r"[a-zà-ÿ']+", text.lower()[:4000])
    fr = sum(w in {"le", "la", "les", "des", "et", "vous", "nous", "pour", "avec", "une", "est", "dans"} for w in words)
    en = sum(w in {"the", "and", "you", "we", "for", "with", "our", "is", "are", "of", "to", "will"} for w in words)
    return "en" if en > fr * 1.2 else "fr"


def format_month(value: str, lang: str) -> str:
    if not value:
        return ""
    y, _, m = value.partition("-")
    return f"{MONTHS[lang][int(m) - 1]} {y}" if m else y


def format_period(start: str, end: str, current: bool, lang: str = "fr") -> str:
    now = "aujourd'hui" if lang == "fr" else "present"
    s, e = format_month(start, lang), (now if current else format_month(end, lang))
    if s and e:
        return f"{s} – {e}"
    return s or e


def _bullets_from(description: str, limit: int = 4) -> list[str]:
    parts = re.split(r"\n|•|(?<=[.!?])\s+(?=[A-ZÀ-Ý])", description or "")
    out = [p.strip(" -–*\t.;") for p in parts if len(p.strip(" -–*\t.;")) > 3]
    return [p[:220] for p in out[:limit]]


def full_name(fp: FullProfile) -> str:
    return " ".join(x for x in [fp.profile.first_name, fp.profile.last_name] if x).strip()


def _relevant_skills(fp: FullProfile, job: Job, limit: int = 15) -> list[str]:
    """Compétences du profil, celles demandées par l'offre en premier."""
    tax = get_taxonomy()
    owned = {s.normalized: s for s in fp.skills}
    out: list[str] = []
    for name in job.required_skills + job.nice_to_have_skills:
        s = owned.get(tax.key(name))
        if s and s.name not in out:
            out.append(s.name)
    for s in sorted(fp.skills, key=lambda s: -LEVEL_RANK.get(s.level, 0)):
        if s.name not in out and s.category != "language":
            out.append(s.name)
    return out[:limit]


def _facts(fp: FullProfile, lang: str) -> dict:
    """Partie factuelle du CV, toujours issue de la base."""
    p = fp.profile
    return {
        "experiences": [{"id": e.id, "title": e.title, "company": e.company, "location": e.location,
                         "period": format_period(e.start_date, e.end_date, e.current, lang),
                         "bullets": _bullets_from(e.description)} for e in fp.experiences],
        "education": [{"school": e.school, "degree": " – ".join(x for x in [e.degree, e.field] if x),
                       "period": format_period(e.start_date, e.end_date, e.current, lang), "grade": e.grade}
                      for e in fp.education],
        "certificates": [{"name": c.name, "issuer": c.issuer, "date": format_month(c.issued_date, lang)}
                         for c in fp.certificates],
        "languages": list(p.languages or []) or [{"name": s.name, "level": ""} for s in fp.skills
                                                 if s.category == "language"],
    }


def profile_for_prompt(fp: FullProfile) -> str:
    p = fp.profile
    lines = [f"Nom : {full_name(fp)}", f"Titre : {p.headline}", f"Ville : {p.city} {p.country}",
             f"Années d'expérience : {fp.years}", f"Résumé : {p.summary}",
             "Compétences : " + ", ".join(f"{s.name} ({s.level})" for s in fp.skills),
             "Langues : " + ", ".join(f"{lg.get('name')} {lg.get('level', '')}" for lg in (p.languages or []))]
    lines.append("Expériences :")
    for e in fp.experiences:
        lines.append(f"- id={e.id} | {e.title} | {e.company} | {format_period(e.start_date, e.end_date, e.current)}"
                     f" | {e.description[:800]}")
    lines.append("Formation :")
    lines += [f"- {e.degree} {e.field} | {e.school} | {format_period(e.start_date, e.end_date, e.current)}"
              for e in fp.education]
    if fp.certificates:
        lines.append("Certificats : " + ", ".join(c.name for c in fp.certificates))
    return "\n".join(lines)


def job_for_prompt(job: Job) -> str:
    return "\n".join([
        f"Poste : {job.title}", f"Entreprise : {job.company}", f"Lieu : {job.location}",
        "Compétences exigées : " + ", ".join(job.required_skills),
        "Compétences souhaitées : " + ", ".join(job.nice_to_have_skills),
        f"Description :\n{job.description[:6000]}",
    ])


def _lang_name(lang: str) -> str:
    return "français" if lang == "fr" else "anglais"


# --- CV adapté ------------------------------------------------------------------
def tailored_cv_rules(fp: FullProfile, job: Job, lang: str) -> dict:
    p = fp.profile
    skills = _relevant_skills(fp, job)
    summary = p.summary
    if not summary:
        years = f"{fp.years:g} an(s) d'expérience" if lang == "fr" else f"{fp.years:g} year(s) of experience"
        summary = (f"{p.headline or job.title}, {years}, compétences en {', '.join(skills[:4])}." if lang == "fr"
                   else f"{p.headline or job.title} with {years}, skilled in {', '.join(skills[:4])}.")
    return {"headline": p.headline or job.title, "summary": summary, "skills": skills, **_facts(fp, lang)}


def tailored_cv_llm(fp: FullProfile, job: Job, lang: str) -> dict:
    data = llm.chat_json(prompts.TAILORED_CV_SYSTEM,
                         f"Langue : {_lang_name(lang)}\n\nPROFIL\n{profile_for_prompt(fp)}\n\nOFFRE\n{job_for_prompt(job)}",
                         max_tokens=2500)
    base = tailored_cv_rules(fp, job, lang)
    tax = get_taxonomy()
    owned, _ = owned_and_implied(fp)
    by_key = {s.normalized: s.name for s in fp.skills}
    skills = []
    for name in data.get("skills") or []:  # garde-fou : uniquement des compétences du profil
        key = tax.key(str(name))
        if key in owned and by_key.get(key, str(name)) not in skills:
            skills.append(by_key.get(key, str(name)))
    exp_by_id = {e["id"]: e for e in base["experiences"]}
    ordered = []
    for item in data.get("experiences") or []:
        try:
            exp = exp_by_id.pop(int(item.get("id")))
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        bullets = [str(b).strip()[:220] for b in (item.get("bullets") or []) if str(b).strip()][:4]
        ordered.append({**exp, "bullets": bullets or exp["bullets"]})
    ordered += list(exp_by_id.values())  # expériences oubliées par le modèle : conservées
    return {**base,
            "headline": str(data.get("headline") or base["headline"])[:150],
            "summary": str(data.get("summary") or base["summary"])[:800],
            "skills": skills or base["skills"],
            "experiences": ordered}


# --- Lettre de motivation ---------------------------------------------------------
def cover_letter_rules(fp: FullProfile, job: Job, lang: str) -> tuple[str, str]:
    name = full_name(fp) or ("Le candidat" if lang == "fr" else "The applicant")
    company = job.company or ("votre entreprise" if lang == "fr" else "your company")
    m = compute_match(fp, job)
    strengths = [s["name"] for s in m.matched_skills if s["how"] == "profil"][:4] or _relevant_skills(fp, job, 4)
    last = fp.experiences[0] if fp.experiences else None
    if lang == "fr":
        exp = (f"Lors de mon expérience de {last.title}{' chez ' + last.company if last.company else ''}, "
               f"j'ai pu mettre en pratique ces compétences sur des projets concrets. ") if last else ""
        body = (f"Madame, Monsieur,\n\n"
                f"Votre offre de {job.title} chez {company} a retenu toute mon attention, car elle correspond "
                f"précisément à mon parcours et au poste que je recherche.\n\n"
                f"Je maîtrise notamment {', '.join(strengths)}, des compétences au cœur de ce poste. {exp}"
                f"Ces expériences m'ont appris à travailler avec rigueur et à livrer des résultats utiles.\n\n"
                f"Rejoindre {company} serait l'occasion de mettre ces acquis au service de votre équipe tout en "
                f"continuant à progresser. Je serais ravi d'échanger avec vous lors d'un entretien.\n\n"
                f"Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.\n\n{name}")
        subject = f"Candidature au poste de {job.title}"
    else:
        exp = (f"As {last.title}{' at ' + last.company if last.company else ''}, I applied these skills to real "
               f"projects. ") if last else ""
        body = (f"Dear Hiring Manager,\n\n"
                f"I am writing to apply for the {job.title} position at {company}, which closely matches my "
                f"background and the role I am looking for.\n\n"
                f"My skills include {', '.join(strengths)}, which are central to this role. {exp}"
                f"These experiences taught me to work rigorously and deliver useful results.\n\n"
                f"I would welcome the opportunity to bring these skills to your team and to discuss my "
                f"application in an interview.\n\nKind regards,\n\n{name}")
        subject = f"Application for the {job.title} position"
    return subject, body


def cover_letter_llm(fp: FullProfile, job: Job, lang: str) -> tuple[str, str]:
    data = llm.chat_json(prompts.COVER_LETTER_SYSTEM,
                         f"Langue : {_lang_name(lang)}\n\nPROFIL\n{profile_for_prompt(fp)}\n\nOFFRE\n{job_for_prompt(job)}",
                         max_tokens=1500)
    letter = str(data.get("letter") or "").strip()
    if len(letter) < 200:
        raise llm.LLMUnavailable("lettre générée trop courte")
    subject = str(data.get("subject") or "").strip()[:200] or cover_letter_rules(fp, job, lang)[0]
    return subject, letter


# --- Réponses aux questions fréquentes -------------------------------------------
def answers_rules(fp: FullProfile, job: Job, lang: str, questions: list[str]) -> list[dict]:
    skills = ", ".join(_relevant_skills(fp, job, 3))
    company = job.company or ("votre entreprise" if lang == "fr" else "your company")
    last = fp.experiences[0] if fp.experiences else None
    templates_fr = [
        f"Le poste de {job.title} correspond à ce que je veux faire et {company} me permettrait d'y progresser.",
        f"Mon profil couvre les compétences clés du poste ({skills})"
        + (f", mises en pratique comme {last.title}." if last else "."),
        f"{last.title} : {(_bullets_from(last.description, 1) or [''])[0]}" if last else "",
        "Je suis disponible rapidement.",
    ]
    templates_en = [
        f"The {job.title} role matches what I want to do, and {company} would help me grow in it.",
        f"My profile covers the key skills for this role ({skills})" + (f", applied as {last.title}." if last else "."),
        f"{last.title}: {(_bullets_from(last.description, 1) or [''])[0]}" if last else "",
        "I can start soon.",
    ]
    t = templates_fr if lang == "fr" else templates_en
    return [{"question": q, "answer": t[i] if i < len(t) else ""} for i, q in enumerate(questions)]


def answers_llm(fp: FullProfile, job: Job, lang: str, questions: list[str]) -> list[dict]:
    data = llm.chat_json(prompts.ANSWERS_SYSTEM,
                         f"Langue : {_lang_name(lang)}\n\nQUESTIONS\n" + "\n".join(f"- {q}" for q in questions)
                         + f"\n\nPROFIL\n{profile_for_prompt(fp)}\n\nOFFRE\n{job_for_prompt(job)}", max_tokens=1500)
    got = {normalize(str(a.get("question", ""))): str(a.get("answer", "")).strip()
           for a in data.get("answers") or [] if isinstance(a, dict)}
    items = data.get("answers") or []
    out = []
    for i, q in enumerate(questions):
        ans = got.get(normalize(q)) or (str(items[i].get("answer", "")).strip() if i < len(items)
                                        and isinstance(items[i], dict) else "")
        out.append({"question": q, "answer": ans[:1500]})
    return out


# --- Orchestration --------------------------------------------------------------
def generate(fp: FullProfile, job: Job, lang: str, parts: set[str], questions: list[str] | None = None) -> dict:
    """Renvoie les éléments générés + la méthode utilisée et un éventuel avertissement."""
    use_llm = llm.llm_configured()
    out: dict = {"generated_by": "llm" if use_llm else "rules", "warning": ""}
    questions = questions or DEFAULT_QUESTIONS[lang]

    def attempt(llm_fn, rules_fn):
        if use_llm:
            try:
                return llm_fn()
            except llm.LLMUnavailable as e:
                out["generated_by"] = "rules"
                out["warning"] = f"L'IA n'a pas répondu ({e}) : version simplifiée générée."
        return rules_fn()

    if "cv" in parts:
        out["tailored_cv"] = attempt(lambda: tailored_cv_llm(fp, job, lang), lambda: tailored_cv_rules(fp, job, lang))
    if "letter" in parts:
        out["subject"], out["cover_letter"] = attempt(lambda: cover_letter_llm(fp, job, lang),
                                                      lambda: cover_letter_rules(fp, job, lang))
    if "answers" in parts:
        out["answers"] = attempt(lambda: answers_llm(fp, job, lang, questions),
                                 lambda: answers_rules(fp, job, lang, questions))
    return out


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I)
_IGNORED_EMAIL = re.compile(r"(no-?reply|donotreply|privacy|dpo|gdpr|rgpd|example\.)", re.I)


def find_contact_email(text: str) -> str:
    """Adresse de candidature citée dans l'offre (hors no-reply, RGPD...)."""
    for m in EMAIL_RE.finditer(text or ""):
        if not _IGNORED_EMAIL.search(m.group(0)):
            return m.group(0).strip(".").lower()
    return ""


FULL_MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
                  "novembre", "décembre"]


def today_str(lang: str) -> str:
    d = date.today()
    if lang == "fr":
        return f"{'1er' if d.day == 1 else d.day} {FULL_MONTHS_FR[d.month - 1]} {d.year}"
    return d.strftime("%B %d, %Y").replace(" 0", " ")
