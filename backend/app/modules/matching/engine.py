"""Moteur de matching profil <-> offre, transparent (CDCF 4.3).

Le score final (0-100) est une moyenne pondérée de critères indépendants. Chaque critère renvoie
un sous-score et une explication en clair ; les critères non évaluables (ex. l'offre n'indique pas
d'expérience minimale) sont retirés et les poids renormalisés.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from urllib.parse import quote_plus

from sqlalchemy.orm import Session

from app.modules.jobs.models import Job
from app.modules.matching import embeddings
from app.modules.matching.skills import get_taxonomy, normalize
from app.modules.profile.service import FullProfile

WEIGHTS = {
    "required_skills": 40,
    "semantic": 20,
    "nice_skills": 10,
    "experience": 10,
    "location": 10,
    "education": 5,
    "title": 5,
}
LEVEL_CREDIT = {"beginner": 0.6, "intermediate": 0.85, "advanced": 1.0, "expert": 1.0}
IMPLIED_CREDIT = 0.75  # compétence déduite (ex. Django => Python)
EDU_RANK = {"bac": 1, "bac+2": 2, "bac+3": 3, "bac+5": 5, "doctorat": 8}
CRITICAL_COUNT = 5  # les N premières compétences exigées sont jugées critiques


@dataclass
class Criterion:
    key: str
    label: str
    score: float  # 0..1
    weight: float
    detail: str


@dataclass
class MatchResult:
    score: int
    band: str  # strong|medium|weak (vert/orange/rouge)
    criteria: list[Criterion]
    matched_skills: list[dict] = field(default_factory=list)
    missing_skills: list[dict] = field(default_factory=list)
    semantic_mode: str = "lexical"


def band_for(score: int) -> str:
    if score > 70:
        return "strong"
    if score >= 40:
        return "medium"
    return "weak"


def learning_links(skill: str) -> list[dict]:
    q = quote_plus(skill)
    return [
        {"label": "Coursera", "url": f"https://www.coursera.org/search?query={q}"},
        {"label": "YouTube", "url": f"https://www.youtube.com/results?search_query={q}+tutorial"},
        {"label": "freeCodeCamp", "url": f"https://www.freecodecamp.org/news/search/?query={q}"},
    ]


# --- Textes utilisés pour la similarité sémantique ------------------------
def profile_text(fp: FullProfile) -> str:
    p = fp.profile
    parts = [p.headline, " ".join(p.desired_titles or []), p.summary,
             "Compétences : " + ", ".join(s.name for s in fp.skills)]
    parts += [f"{e.title} {e.company}. {e.description[:600]}" for e in fp.experiences[:6]]
    parts += [f"{e.degree} {e.field}" for e in fp.education[:3]]
    return "\n".join(x for x in parts if x)


def job_text(job: Job) -> str:
    return "\n".join(x for x in [
        job.title, job.summary, "Compétences : " + ", ".join(job.required_skills + job.nice_to_have_skills),
        job.description[:3000],
    ] if x)


_profile_vec_cache: dict[str, list[float]] = {}


def _profile_vector(fp: FullProfile) -> list[float] | None:
    text = profile_text(fp)
    key = hashlib.sha1(text.encode()).hexdigest()
    if key not in _profile_vec_cache:
        vecs = embeddings.embed([text])
        if vecs is None:
            return None
        if len(_profile_vec_cache) > 500:
            _profile_vec_cache.clear()
        _profile_vec_cache[key] = vecs[0]
    return _profile_vec_cache[key]


def ensure_job_embeddings(db: Session, jobs: list[Job]) -> None:
    """Calcule et met en cache les vecteurs manquants (en lot)."""
    name = embeddings.model_name()
    if name is None:
        return
    todo = [j for j in jobs if not j.embedding or j.embedding_model != name]
    if not todo:
        return
    vecs = embeddings.embed([job_text(j) for j in todo]) or []
    for job, vec in zip(todo, vecs, strict=False):
        job.embedding, job.embedding_model = vec, name
    db.commit()


# --- Compétences du candidat -----------------------------------------------
LANGUAGE_LEVEL = {"natif": "expert", "native": "expert", "bilingue": "expert", "c2": "expert", "c1": "advanced",
                  "courant": "advanced", "b2": "advanced", "b1": "intermediate", "a2": "beginner", "a1": "beginner"}


def owned_and_implied(fp: FullProfile) -> tuple[dict[str, str], set[str]]:
    """owned : compétences déclarées (clé -> niveau), langues comprises.
    implied : compétences déduites (Django => Python) ou citées dans ses expériences / formations."""
    tax = get_taxonomy()
    owned = {s.normalized: s.level for s in fp.skills}
    for lang in fp.profile.languages or []:
        key = tax.key(str(lang.get("name", "")))
        if key and key not in owned:
            owned[key] = LANGUAGE_LEVEL.get(normalize(str(lang.get("level", ""))), "intermediate")
    names = [s.name for s in fp.skills]
    texts = [f"{e.title} {e.description}" for e in fp.experiences] + [f"{e.degree} {e.field}" for e in fp.education]
    mentioned = tax.detect("\n".join(texts))
    implied = {normalize(x) for x in tax.implied(names + mentioned)} | {normalize(x) for x in mentioned}
    return owned, implied - set(owned)


# --- Critères -------------------------------------------------------------
def _skill_coverage(job_skills: list[str], owned: dict[str, str], implied: set[str]):
    """Retourne (score 0..1, matched[], missing[(rang, nom)]) pour une liste de compétences demandées."""
    tax = get_taxonomy()
    matched, missing, credit = [], [], 0.0
    for rank, name in enumerate(job_skills):
        key = tax.key(name)
        display = tax.canonical_or_self(name)
        if key in owned:
            c = LEVEL_CREDIT.get(owned[key], 0.85)
            matched.append({"name": display, "how": "profil", "level": owned[key]})
        elif key in implied:
            c = IMPLIED_CREDIT
            matched.append({"name": display, "how": "déduite", "level": None})  # implicite ou citée dans le parcours
        else:
            c = 0.0
            missing.append((rank, display))
        credit += c
    return (credit / len(job_skills) if job_skills else None), matched, missing


def _location(fp: FullProfile, job: Job) -> tuple[float | None, str]:
    p = fp.profile
    pref = p.remote_preference or "any"
    if job.remote == "remote":
        if pref in ("remote", "any", "hybrid"):
            return 1.0, "Poste en télétravail, compatible avec tes préférences"
        return 0.5, "Poste en télétravail alors que tu préfères le présentiel"
    loc = normalize(job.location)
    if not loc:
        return None, ""
    wanted = [normalize(x) for x in [p.city, *(p.desired_locations or [])] if x]
    if any(w and (w in loc or loc in w) for w in wanted):
        return 1.0, f"Localisation « {job.location} » dans tes zones de recherche"
    if p.country and normalize(p.country) in loc:
        return 0.6, f"Même pays ({p.country}), mais autre ville"
    if pref == "remote":
        return 0.2, "Poste sur site alors que tu cherches du télétravail"
    if not wanted and not p.country:
        return None, ""
    return 0.25, f"« {job.location} » hors de tes zones de recherche"


def _experience(fp: FullProfile, job: Job) -> tuple[float | None, str]:
    if not job.experience_min_years:
        return None, ""
    have, need = fp.years, job.experience_min_years
    detail = f"{have:g} an(s) d'expérience pour {need:g} demandé(s)".replace(".", ",")
    return (1.0 if have >= need else max(0.0, have / need)), detail


def _education(fp: FullProfile, job: Job) -> tuple[float | None, str]:
    need = EDU_RANK.get(job.education_level)
    if not need:
        return None, ""
    have = max((EDU_RANK.get(e.level, 0) for e in fp.education), default=0)
    if have == 0:
        return 0.5, f"Niveau {job.education_level} demandé ; niveau d'études non renseigné dans ton profil"
    if have >= need:
        return 1.0, f"Niveau {job.education_level} demandé, ton niveau correspond"
    return have / need, f"Niveau {job.education_level} demandé, ton niveau est inférieur"


def _title(fp: FullProfile, job: Job) -> tuple[float | None, str]:
    wanted = [t for t in (fp.profile.desired_titles or []) if t] or ([fp.profile.headline] if fp.profile.headline else [])
    if not wanted:
        return None, ""

    def words(t: str) -> set[str]:
        return {w for w in re.findall(r"[a-z0-9+#.]{2,}", normalize(t)) if w not in {"h", "f", "de", "en", "et", "senior", "junior"}}
    jt = words(job.title)
    best = max((len(words(w) & jt) / max(1, len(words(w))) for w in wanted), default=0.0)
    return best, ("Intitulé proche du poste que tu vises" if best >= 0.5 else "Intitulé différent des postes que tu vises")


def compute_match(fp: FullProfile, job: Job) -> MatchResult:
    owned, implied = owned_and_implied(fp)

    criteria: list[Criterion] = []
    req_score, req_matched, req_missing = _skill_coverage(job.required_skills, owned, implied)
    if req_score is not None:
        criteria.append(Criterion("required_skills", "Compétences exigées", req_score, WEIGHTS["required_skills"],
                                  f"{len(req_matched)}/{len(job.required_skills)} compétences exigées couvertes"))
    nice_score, nice_matched, nice_missing = _skill_coverage(job.nice_to_have_skills, owned, implied)
    if nice_score is not None:
        criteria.append(Criterion("nice_skills", "Compétences souhaitées", nice_score, WEIGHTS["nice_skills"],
                                  f"{len(nice_matched)}/{len(job.nice_to_have_skills)} compétences « un plus » couvertes"))

    # Similarité sémantique globale (profil complet vs offre complète)
    pvec = _profile_vector(fp)
    if pvec is not None and job.embedding:
        sim = embeddings.cosine(pvec, job.embedding)
        sem, mode = min(1.0, max(0.0, (sim - 0.15) / 0.5)), "semantic"
    else:
        sim = embeddings.lexical_similarity(profile_text(fp), job_text(job))
        sem, mode = min(1.0, sim / 0.45), "lexical"  # ~0.35 = très proche en lexical
    criteria.append(Criterion("semantic", "Proximité globale du parcours", sem, WEIGHTS["semantic"],
                              "Analyse sémantique de ton parcours et de l'offre" if mode == "semantic"
                              else "Comparaison du vocabulaire de ton profil et de l'offre"))

    for key, label, fn in [("experience", "Expérience", _experience), ("education", "Formation", _education),
                           ("location", "Localisation", _location), ("title", "Poste visé", _title)]:
        s, detail = fn(fp, job)
        if s is not None:
            criteria.append(Criterion(key, label, s, WEIGHTS[key], detail))

    total_w = sum(c.weight for c in criteria)
    score = round(100 * sum(c.score * c.weight for c in criteria) / total_w) if total_w else 0
    for c in criteria:  # poids exprimés en % du total effectif
        c.weight = round(100 * c.weight / total_w, 1)

    missing = [{"name": n, "importance": "critique" if rank < CRITICAL_COUNT else "important",
                "resources": learning_links(n)} for rank, n in req_missing]
    missing += [{"name": n, "importance": "souhaitable", "resources": learning_links(n)} for _, n in nice_missing]

    return MatchResult(score=score, band=band_for(score), criteria=criteria,
                       matched_skills=req_matched + nice_matched, missing_skills=missing, semantic_mode=mode)
