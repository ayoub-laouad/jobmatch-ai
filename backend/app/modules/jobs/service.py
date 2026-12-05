from __future__ import annotations

import hashlib
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.jobs.analysis import analyze_llm, analyze_rules, html_to_text, looks_like_html
from app.modules.jobs.models import Job
from app.modules.jobs.sources.base import RawJob
from app.modules.jobs.sources.connectors import SOURCES
from app.modules.matching.engine import ensure_job_embeddings
from app.modules.matching.skills import normalize

log = logging.getLogger(__name__)


def fingerprint(title: str, company: str, location: str, scope: str = "") -> str:
    """Même intitulé + même entreprise + même ville => même offre, même publiée sur plusieurs sites."""
    city = normalize(location.split(",")[0].split("(")[0])
    key = "|".join([scope, normalize(title), normalize(company), city])
    return hashlib.sha256(key.encode()).hexdigest()


def apply_analysis(job: Job, analysis: dict, by: str) -> None:
    for field in ["required_skills", "nice_to_have_skills", "soft_skills", "experience_min_years",
                  "education_level", "missions", "summary", "salary"]:
        if field in analysis and analysis[field] not in (None, "", []):
            setattr(job, field, analysis[field])
    if analysis.get("remote") and analysis["remote"] != "unknown":
        job.remote = analysis["remote"]
    if analysis.get("contract_type") and not job.contract_type:
        job.contract_type = analysis["contract_type"]
    job.analyzed_by = by
    job.embedding = None  # le texte d'analyse a changé : vecteur à recalculer


def upsert_raw_jobs(db: Session, raws: list[RawJob]) -> dict:
    created = duplicates = 0
    seen: set[str] = set()
    for raw in raws:
        if not raw.title:
            continue
        fp = fingerprint(raw.title, raw.company, raw.location)
        if fp in seen or db.scalar(select(Job.id).where(Job.fingerprint == fp)):
            duplicates += 1
            continue
        seen.add(fp)
        description = html_to_text(raw.description_html)
        job = Job(source=raw.source, external_id=raw.external_id[:200], url=raw.url[:1000], fingerprint=fp,
                  title=raw.title[:300], company=raw.company[:300], location=raw.location[:300],
                  description=description, published_at=raw.published_at, salary=raw.salary[:200],
                  contract_type=raw.contract_type[:50], remote="remote" if raw.remote else "unknown")
        apply_analysis(job, analyze_rules(job.title, description + "\n" + " ".join(raw.tags or [])), "rules")
        if raw.remote:
            job.remote = "remote"
        db.add(job)
        created += 1
    db.commit()
    return {"created": created, "duplicates": duplicates}


def sync_sources(db: Session, query: str = "", sources: list[str] | None = None, limit: int = 50) -> dict:
    report = {}
    for name in sources or list(SOURCES):
        src = SOURCES.get(name)
        if src is None:
            report[name] = {"error": "source inconnue"}
            continue
        if not src.available():
            report[name] = {"skipped": "clé API non configurée"}
            continue
        try:
            raws = src.fetch(query=query, limit=limit)
            report[name] = {"fetched": len(raws), **upsert_raw_jobs(db, raws)}
            # pré-calcul des vecteurs sémantiques pour que la liste s'affiche vite ensuite
            ensure_job_embeddings(db, list(db.scalars(select(Job).where(Job.embedding.is_(None)).limit(500))))
        except Exception as e:  # une source en panne ne bloque pas les autres
            log.warning("Source %s en échec : %s", name, e)
            db.rollback()
            report[name] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    return report


def import_job_text(db: Session, user_id: int, text: str, title: str = "", company: str = "",
                    location: str = "", url: str = "") -> Job:
    """Import manuel d'une offre collée par l'utilisateur (fonctionne pour n'importe quel site)."""
    description = html_to_text(text) if looks_like_html(text) or "&lt;" in text else text.strip()
    llm_result = analyze_llm(title, company, description)
    if llm_result:
        title = title or llm_result["title"]
        company = company or llm_result["company"]
        location = location or llm_result["location"]
    if not title:
        title = next((ln.strip() for ln in description.splitlines() if ln.strip()), "Offre importée")[:300]
    job = Job(source="manual", url=url[:1000], imported_by=user_id, title=title[:300], company=company[:300],
              location=location[:300], description=description,
              fingerprint=fingerprint(title, company, location, scope=f"user:{user_id}:{hashlib.md5(description.encode()).hexdigest()}"))
    apply_analysis(job, analyze_rules(title, description), "rules")
    if llm_result:
        apply_analysis(job, llm_result, "llm")
    existing = db.scalar(select(Job).where(Job.fingerprint == job.fingerprint))
    if existing:
        return existing
    db.add(job)
    db.commit()
    return job


def reanalyze_with_llm(db: Session, job: Job) -> bool:
    result = analyze_llm(job.title, job.company, job.description)
    if not result:
        return False
    apply_analysis(job, result, "llm")
    db.commit()
    return True
