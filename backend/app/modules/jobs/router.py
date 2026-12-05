from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select

from app.modules.ai import llm
from app.modules.auth.deps import DB, CurrentUser
from app.modules.jobs import schemas as sc
from app.modules.jobs.models import Job
from app.modules.jobs.service import import_job_text, reanalyze_with_llm, sync_sources
from app.modules.jobs.sources.connectors import SOURCES
from app.modules.matching.engine import MatchResult, compute_match, ensure_job_embeddings
from app.modules.matching.skills import normalize
from app.modules.profile.service import load_full_profile

router = APIRouter(prefix="/jobs", tags=["jobs"])
MAX_SCORED_CANDIDATES = 400  # on score au plus N offres récentes par requête


def _summary(m: MatchResult) -> sc.MatchSummary:
    return sc.MatchSummary(score=m.score, band=m.band, missing_count=len(m.missing_skills),
                           top_missing=[x["name"] for x in m.missing_skills[:3]])


def _detail(m: MatchResult) -> sc.MatchDetail:
    return sc.MatchDetail(score=m.score, band=m.band, semantic_mode=m.semantic_mode,
                          criteria=[sc.CriterionOut(**c.__dict__) for c in m.criteria],
                          matched_skills=m.matched_skills, missing_skills=m.missing_skills)


def _visible(user_id: int):
    return or_(Job.imported_by.is_(None), Job.imported_by == user_id)


def _card(job: Job, match: MatchResult | None) -> sc.JobCard:
    card = sc.JobCard.model_validate(job)
    card.is_imported = job.imported_by is not None
    card.match = _summary(match) if match else None
    return card


@router.get("", response_model=sc.JobPage)
def list_jobs(db: DB, user: CurrentUser,
              q: str = Query("", max_length=100),
              remote: Literal["", "remote", "hybrid", "onsite"] = "",
              source: str = "",
              min_score: int = Query(0, ge=0, le=100),
              sort: Literal["score", "date"] = "score",
              page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=50)):
    stmt = select(Job).where(_visible(user.id))
    if source:
        stmt = stmt.where(Job.source == source)
    if remote:
        stmt = stmt.where(Job.remote == remote)
    jobs = list(db.scalars(stmt.order_by(Job.published_at.desc().nulls_last(), Job.id.desc())
                           .limit(MAX_SCORED_CANDIDATES if not q else 2000)))
    if q:  # recherche plein texte simple, insensible aux accents
        words = normalize(q).split()
        jobs = [j for j in jobs if all(w in normalize(f"{j.title} {j.company} {j.location} {' '.join(j.required_skills)}")
                                       for w in words)][:MAX_SCORED_CANDIDATES]

    fp = load_full_profile(db, user.id)
    ensure_job_embeddings(db, jobs)
    scored = [(j, compute_match(fp, j)) for j in jobs]
    scored = [(j, m) for j, m in scored if m.score >= min_score]
    if sort == "score":
        scored.sort(key=lambda x: x[1].score, reverse=True)

    start = (page - 1) * page_size
    return sc.JobPage(items=[_card(j, m) for j, m in scored[start:start + page_size]],
                      total=len(scored), page=page, page_size=page_size)


@router.get("/sources")
def list_sources(db: DB, user: CurrentUser):
    counts = dict(db.execute(select(Job.source, func.count()).where(_visible(user.id)).group_by(Job.source)).all())
    out = [{"name": s.name, "label": s.label, "requires_key": s.requires_key, "available": s.available(),
            "count": counts.get(s.name, 0)} for s in SOURCES.values()]
    out.append({"name": "manual", "label": "Importées par toi", "requires_key": False, "available": True,
                "count": counts.get("manual", 0)})
    return out


@router.post("/sync")
def sync(data: sc.SyncIn, db: DB, user: CurrentUser):
    """Récupère des offres depuis les sources publiques (déclenchement manuel)."""
    return sync_sources(db, query=data.query, sources=data.sources, limit=data.limit)


@router.post("/import", response_model=sc.JobDetail, status_code=status.HTTP_201_CREATED)
def import_job(data: sc.ImportJobIn, db: DB, user: CurrentUser):
    job = import_job_text(db, user.id, data.text, data.title, data.company, data.location, data.url)
    return _job_detail(db, user.id, job)


def _get_visible(db, job_id: int, user_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or (job.imported_by is not None and job.imported_by != user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Offre introuvable")
    return job


def _job_detail(db, user_id: int, job: Job) -> sc.JobDetail:
    fp = load_full_profile(db, user_id)
    ensure_job_embeddings(db, [job])
    m = compute_match(fp, job)
    detail = sc.JobDetail.model_validate(job)
    detail.is_imported = job.imported_by is not None
    detail.match = _summary(m)
    detail.match_detail = _detail(m)
    return detail


@router.get("/{job_id}", response_model=sc.JobDetail)
def get_job(job_id: int, db: DB, user: CurrentUser):
    return _job_detail(db, user.id, _get_visible(db, job_id, user.id))


@router.post("/{job_id}/analyze", response_model=sc.JobDetail)
def analyze_job(job_id: int, db: DB, user: CurrentUser):
    """Analyse approfondie de l'offre par l'IA (extraction fine des compétences exigées / souhaitées)."""
    job = _get_visible(db, job_id, user.id)
    if not llm.llm_configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Aucun modèle IA configuré")
    if not reanalyze_with_llm(db, job):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Le service IA n'a pas répondu, réessaie plus tard")
    return _job_detail(db, user.id, job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, db: DB, user: CurrentUser):
    job = _get_visible(db, job_id, user.id)
    if job.imported_by != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seules les offres que tu as importées peuvent être supprimées")
    db.delete(job)
    db.commit()
