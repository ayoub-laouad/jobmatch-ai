"""Texte de CV -> brouillon de profil structuré. LLM si disponible, sinon règles."""
from __future__ import annotations

import logging
import re

from pydantic import ValidationError

from app.modules.ai import llm, prompts
from app.modules.cv.schemas import CVDraft
from app.modules.matching.skills import get_taxonomy

log = logging.getLogger(__name__)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?:\+|00)?\d[\d\s().-]{7,18}\d")
_LINKEDIN = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[\w\-%]+/?", re.I)


RULES_WARNING = ("Analyse simplifiée : seules les coordonnées et les compétences ont été détectées. "
                 "Ajoute tes expériences et formations à la main, ou réessaie l'import.")


def extract_with_rules(text: str, reason: str = "") -> CVDraft:
    tax = get_taxonomy()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    email = (_EMAIL.search(text) or [""])[0]
    phone = next((m.strip() for m in _PHONE.findall(text) if len(re.sub(r"\D", "", m)) >= 9), "")
    linkedin = (_LINKEDIN.search(text) or [""])[0]
    # Heuristique : le nom est souvent la 1re ligne courte sans chiffres ni @
    name_line = next((ln for ln in lines[:5] if 1 < len(ln.split()) <= 4 and not re.search(r"[\d@:/]", ln)), "")
    first, _, last = name_line.partition(" ")
    skills = [{"name": n, "level": "intermediate", "category": tax.category(n)} for n in tax.detect(text)]
    return CVDraft.model_validate({
        "personal": {"first_name": first.title(), "last_name": last.upper() if last.isupper() else last,
                     "email": email.lower(), "phone": phone, "linkedin_url": linkedin},
        "skills": skills[:60],
        "method": "rules",
        "warnings": [f"{reason} {RULES_WARNING}".strip()],
    })


def extract_with_llm(text: str) -> CVDraft:
    """Lève llm.LLMUnavailable si l'IA n'est pas configurée ou échoue."""
    data = llm.chat_json(prompts.CV_EXTRACTION_SYSTEM, f"CV :\n\n{text[:15000]}", max_tokens=4000)
    data["method"] = "llm"
    try:
        draft = CVDraft.model_validate(data)
    except ValidationError as e:
        log.warning("Sortie LLM non conforme, nettoyage : %s", e.error_count())
        draft = CVDraft.model_validate(_sanitize(data))
    # Normalisation des noms de compétences + complément par le référentiel
    tax = get_taxonomy()
    seen, skills = set(), []
    for s in draft.skills:
        name = tax.canonical_or_self(s.name)
        if tax.key(name) not in seen:
            seen.add(tax.key(name))
            skills.append(s.model_copy(update={"name": name, "category": s.category if s.category != "other" else tax.category(name)}))
    for name in tax.detect(text):
        if tax.key(name) not in seen:
            seen.add(tax.key(name))
            skills.append(CVDraft.SkillDraft(name=name, category=tax.category(name)))
    draft.skills = skills[:100]
    return draft


def _sanitize(data: dict) -> dict:
    """Garde les éléments valides d'une sortie LLM partiellement incorrecte."""
    clean: dict = {"method": "llm", "warnings": ["Certaines informations n'ont pas pu être lues et ont été ignorées."]}
    p = data.get("personal")
    clean["personal"] = {k: str(v) for k, v in p.items() if isinstance(v, (str, int))} if isinstance(p, dict) else {}
    for key, model in [("skills", CVDraft.SkillDraft), ("experiences", CVDraft.ExperienceDraft),
                       ("education", CVDraft.EducationDraft), ("certificates", CVDraft.CertificateDraft),
                       ("languages", CVDraft.LanguageDraft)]:
        items = []
        for item in data.get(key) or []:
            try:
                items.append(model.model_validate(item).model_dump())
            except (ValidationError, TypeError):
                continue
        clean[key] = items
    try:
        CVDraft.PersonalDraft.model_validate(clean["personal"])
    except ValidationError:
        clean["personal"] = {}
    return clean


def extract_profile(text: str) -> CVDraft:
    if not llm.llm_configured():
        return extract_with_rules(text, "IA non configurée (LLM_API_KEY vide dans backend/.env).")
    try:
        return extract_with_llm(text)
    except llm.LLMUnavailable as e:
        return extract_with_rules(text, f"L'IA n'a pas pu analyser ton CV : {e}.")
