"""Analyse d'une offre (CDCF 4.4.1) : extraction par règles, enrichie par le LLM quand il est configuré."""
from __future__ import annotations

import html
import logging
import re

from app.modules.ai import llm, prompts
from app.modules.matching.skills import get_taxonomy, normalize

log = logging.getLogger(__name__)

_NICE_MARKERS = re.compile(
    r"(un plus|serait un (?:plus|atout)|appr[ée]ci[ée]|souhait[ée]|id[ée]alement|atout|bonus|nice to have|"
    r"is a plus|would be a plus|preferred|ideally|optional|wünschenswert|von vorteil)", re.I)
_SOFT_CATEGORIES = {"soft"}


def html_to_text(raw: str) -> str:
    """HTML -> texte lisible (listes et paragraphes conservés en lignes).

    Certaines sources envoient du HTML « échappé » (&lt;p&gt;) : on décode d'abord les entités,
    sinon les balises réapparaîtraient en clair après le nettoyage.
    """
    if not raw:
        return ""
    t = raw
    for _ in range(3):  # HTML parfois échappé deux fois
        if not re.search(r"&(lt|gt|amp|quot|#\d+);", t):
            break
        t = html.unescape(t)
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    t = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/ul|/ol)\s*/?>", "\n", t)
    t = re.sub(r"(?i)<\s*li[^>]*>", "\n• ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def looks_like_html(text: str) -> bool:
    return bool(re.search(r"</?(p|div|br|li|ul|strong|span|h\d)\b[^>]*>", text, re.I))


def detect_experience_years(text: str) -> float | None:
    n = normalize(text)
    patterns = [
        r"(\d{1,2})\s*\+?\s*(?:a\s*\d{1,2}\s*)?(?:ans|annees|years?|yrs|jahre)\s*(?:minimum\s*)?(?:d\s*|of\s*|an\s*)?(?:experience|exp|berufserfahrung)",
        r"(?:minimum|au moins|at least|mindestens)\s*(?:de\s*)?(\d{1,2})\s*(?:ans|annees|years?|jahre)",
        r"experience\s*(?:de|of|minimum de|d au moins)?\s*(\d{1,2})\s*\+?\s*(?:ans|annees|years?)",
    ]
    values = [int(m) for p in patterns for m in re.findall(p, n)]
    values = [v for v in values if 0 < v <= 20]
    return float(min(values)) if values else None


def detect_education_level(text: str) -> str:
    n = normalize(text)
    if re.search(r"\b(doctorat|phd|ph\.d|doctorate)\b", n):
        return "doctorat"
    m = re.search(r"bac\s*\+\s*(\d)", n)
    if m:
        return {2: "bac+2", 3: "bac+3", 4: "bac+3", 5: "bac+5"}.get(int(m.group(1)), "bac+5")
    if re.search(r"\b(master|ingenieur|engineering degree|msc|m\.sc|diplome d ingenieur)\b", n):
        return "bac+5"
    if re.search(r"\b(licence|bachelor|bsc|b\.sc)\b", n):
        return "bac+3"
    if re.search(r"\b(bts|dut|deug|dts)\b", n):
        return "bac+2"
    return ""


def detect_remote(text: str) -> str:
    n = normalize(text)
    if re.search(r"\b(full remote|100 ?% remote|fully remote|teletravail complet|100 ?% teletravail|remote only)\b", n):
        return "remote"
    if re.search(r"\b(hybride|hybrid|teletravail partiel|\d jours? de teletravail)\b", n):
        return "hybrid"
    if re.search(r"\b(remote|teletravail)\b", n):
        return "remote"
    return "unknown"


def detect_contract(text: str) -> str:
    n = normalize(text)
    for pattern, label in [(r"\bcdi\b|permanent contract|unbefristet", "CDI"), (r"\bcdd\b|fixed[- ]term|befristet", "CDD"),
                           (r"\balternance\b|apprentissage|apprenticeship|ausbildung", "Alternance"),
                           (r"\bstage\b|internship|\bintern\b|praktikum", "Stage"),
                           (r"\bfreelance\b|contractor|independant", "Freelance"),
                           (r"temps partiel|part[- ]time|teilzeit", "Temps partiel")]:
        if re.search(pattern, n):
            return label
    return ""


def analyze_rules(title: str, description: str) -> dict:
    """Analyse sans IA : rapide, gratuite, toujours disponible."""
    tax = get_taxonomy()
    text = f"{title}\n{description}"
    lines = [ln for ln in re.split(r"[\n•;]|(?<=[.!?])\s+", text) if ln.strip()]
    nice_lines = [ln for ln in lines if _NICE_MARKERS.search(ln)]
    main_text = "\n".join(ln for ln in lines if not _NICE_MARKERS.search(ln))

    required, soft = [], []
    for name in tax.detect(main_text):
        (soft if tax.category(name) in _SOFT_CATEGORIES else required).append(name)
    nice = [n for n in tax.detect("\n".join(nice_lines)) if n not in required and n not in soft
            and tax.category(n) not in _SOFT_CATEGORIES]
    return {
        "required_skills": required[:25],
        "nice_to_have_skills": nice[:15],
        "soft_skills": soft[:10],
        "experience_min_years": detect_experience_years(text),
        "education_level": detect_education_level(text),
        "remote": detect_remote(text),
        "contract_type": detect_contract(text),
    }


def analyze_llm(title: str, company: str, description: str) -> dict | None:
    """Analyse fine par LLM ; None si l'IA n'est pas disponible."""
    if not llm.llm_configured():
        return None
    try:
        data = llm.chat_json(prompts.JOB_ANALYSIS_SYSTEM,
                             f"Titre : {title}\nEntreprise : {company}\n\nOffre :\n{description[:12000]}",
                             max_tokens=1500)
    except llm.LLMUnavailable as e:
        log.warning("Analyse LLM impossible : %s", e)
        return None
    tax = get_taxonomy()

    def clean_skills(values) -> list[str]:
        out: list[str] = []
        for v in values or []:
            if isinstance(v, str) and v.strip():
                name = tax.canonical_or_self(v.strip())[:100]
                if name not in out:
                    out.append(name)
        return out

    def as_float(v):
        try:
            f = float(v)
            return f if 0 < f <= 30 else None
        except (TypeError, ValueError):
            return None

    remote = data.get("remote") if data.get("remote") in {"onsite", "hybrid", "remote"} else "unknown"
    edu = data.get("education_level") if data.get("education_level") in {"bac", "bac+2", "bac+3", "bac+5", "doctorat"} else ""
    return {
        "title": str(data.get("title") or "")[:300],
        "company": str(data.get("company") or "")[:300],
        "location": str(data.get("location") or "")[:300],
        "required_skills": clean_skills(data.get("required_skills"))[:25],
        "nice_to_have_skills": clean_skills(data.get("nice_to_have_skills"))[:15],
        "soft_skills": clean_skills(data.get("soft_skills"))[:10],
        "experience_min_years": as_float(data.get("experience_min_years")),
        "education_level": edu,
        "remote": remote,
        "contract_type": str(data.get("contract_type") or "")[:50],
        "missions": [str(m)[:300] for m in (data.get("missions") or []) if m][:10],
        "salary": str(data.get("salary") or "")[:200],
        "summary": str(data.get("summary") or "")[:1000],
    }
