import re
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import utcnow
from app.modules.applications import schemas as sc
from app.modules.applications.mailer import MailError, mail_configured, send_mail
from app.modules.applications.models import Application
from app.modules.applications.pdf import render_cv, render_letter
from app.modules.applications.service import (
    detect_language,
    find_contact_email,
    full_name,
    generate,
    today_str,
)
from app.modules.auth.deps import DB, CurrentUser
from app.modules.jobs.models import Job
from app.modules.matching.engine import compute_match
from app.modules.profile.service import load_full_profile

router = APIRouter(prefix="/applications", tags=["applications"])
FOLLOW_UP_DAYS = 7


def _get(db, app_id: int, user_id: int) -> Application:
    app = db.get(Application, app_id)
    if app is None or app.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidature introuvable")
    return app


def _out(db, app: Application, warning: str = "") -> sc.ApplicationOut:
    job = db.get(Job, app.job_id)
    out = sc.ApplicationOut.model_validate({**{c: getattr(app, c) for c in sc.ApplicationOut.model_fields
                                               if hasattr(app, c) and c != "job"},
                                            "job": sc.JobRef.model_validate(job)})
    out.contact_email = find_contact_email(job.description)
    out.warning = warning
    return out


def _apply_generation(app: Application, result: dict) -> None:
    if "tailored_cv" in result:
        app.tailored_cv = result["tailored_cv"]
    if "cover_letter" in result:
        app.cover_letter = result["cover_letter"]
        app.email_subject = result.get("subject", app.email_subject)
    if "answers" in result:
        app.answers = result["answers"]
    app.generated_by = result["generated_by"]
    if app.status in (None, "draft") and app.cover_letter and app.tailored_cv:
        app.status = "ready"


def _mark_sent(app: Application, via: str, to: str = "") -> None:
    app.status = "sent"
    app.sent_via, app.sent_to, app.sent_at = via, to, utcnow()
    app.follow_up_at = app.sent_at + timedelta(days=FOLLOW_UP_DAYS)


@router.get("", response_model=list[sc.ApplicationSummary])
def list_applications(db: DB, user: CurrentUser):
    apps = list(db.scalars(select(Application).where(Application.user_id == user.id)
                           .order_by(Application.updated_at.desc())))
    fp = load_full_profile(db, user.id)
    now = utcnow()
    out = []
    for a in apps:
        job = db.get(Job, a.job_id)
        m = compute_match(fp, job)
        follow = a.follow_up_at
        if follow is not None and follow.tzinfo is None:  # SQLite renvoie des dates naïves (UTC)
            follow = follow.replace(tzinfo=now.tzinfo)
        out.append(sc.ApplicationSummary(
            id=a.id, status=a.status, job=sc.JobRef.model_validate(job), score=m.score, band=m.band,
            sent_via=a.sent_via, sent_at=a.sent_at, follow_up_at=a.follow_up_at, updated_at=a.updated_at,
            follow_up_due=bool(a.status == "sent" and follow and follow <= now)))
    return out


@router.get("/mail-status")
def mail_status(user: CurrentUser):
    s = get_settings()
    return {"configured": mail_configured(), "from": s.smtp_user if mail_configured() else None}


@router.post("", response_model=sc.ApplicationOut)
def create_application(data: sc.CreateApplicationIn, db: DB, user: CurrentUser, response: Response):
    job = db.get(Job, data.job_id)
    if job is None or (job.imported_by is not None and job.imported_by != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Offre introuvable")
    existing = db.scalar(select(Application).where(Application.user_id == user.id, Application.job_id == job.id))
    if existing:
        return _out(db, existing)
    lang = data.language or detect_language(f"{job.title}\n{job.description}")
    app = Application(user_id=user.id, job_id=job.id, language=lang, status="draft")
    warning = ""
    if data.generate:
        result = generate(load_full_profile(db, user.id), job, lang, {"cv", "letter", "answers"})
        _apply_generation(app, result)
        warning = result["warning"]
    db.add(app)
    db.commit()
    response.status_code = status.HTTP_201_CREATED
    return _out(db, app, warning)


@router.get("/{app_id}", response_model=sc.ApplicationOut)
def get_application(app_id: int, db: DB, user: CurrentUser):
    return _out(db, _get(db, app_id, user.id))


@router.patch("/{app_id}", response_model=sc.ApplicationOut)
def update_application(app_id: int, data: sc.ApplicationUpdate, db: DB, user: CurrentUser):
    app = _get(db, app_id, user.id)
    changes = data.model_dump(exclude_unset=True)
    new_status = changes.pop("status", None)
    if "answers" in changes:
        changes["answers"] = [a.model_dump() if hasattr(a, "model_dump") else a for a in data.answers or []]
    for k, v in changes.items():
        setattr(app, k, v)
    if new_status:
        if new_status == "sent" and app.sent_at is None:
            _mark_sent(app, "manual")
        else:
            app.status = new_status
    db.commit()
    return _out(db, app)


@router.post("/{app_id}/generate", response_model=sc.ApplicationOut)
def regenerate(app_id: int, data: sc.GenerateIn, db: DB, user: CurrentUser):
    app = _get(db, app_id, user.id)
    if data.language:
        app.language = data.language
    questions = data.questions or ([a["question"] for a in app.answers] if app.answers else None)
    result = generate(load_full_profile(db, user.id), db.get(Job, app.job_id), app.language, set(data.parts),
                      questions)
    _apply_generation(app, result)
    db.commit()
    return _out(db, app, result["warning"])


def _slug(text: str) -> str:
    return re.sub(r"[^\w\- ]+", "", text).strip()[:60] or "document"


def _pdf_response(data: bytes, filename: str) -> Response:
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def _cv_pdf(db, app: Application, user_id: int) -> tuple[bytes, str]:
    if not app.tailored_cv:
        raise HTTPException(status.HTTP_409_CONFLICT, "Génère d'abord le CV adapté")
    fp = load_full_profile(db, user_id)
    job = db.get(Job, app.job_id)
    return render_cv(fp, app.tailored_cv, app.language), f"CV {_slug(full_name(fp))} - {_slug(job.company or job.title)}.pdf"


def _letter_pdf(db, app: Application, user_id: int) -> tuple[bytes, str]:
    if not app.cover_letter:
        raise HTTPException(status.HTTP_409_CONFLICT, "Génère d'abord la lettre de motivation")
    fp = load_full_profile(db, user_id)
    job = db.get(Job, app.job_id)
    place = fp.profile.city
    date_line = f"{place}, le {today_str('fr')}" if app.language == "fr" and place else today_str(app.language)
    lettre = "Lettre de motivation" if app.language == "fr" else "Cover letter"
    return (render_letter(fp, app.cover_letter, job.company, date_line),
            f"{lettre} {_slug(full_name(fp))} - {_slug(job.company or job.title)}.pdf")


@router.get("/{app_id}/cv.pdf")
def cv_pdf(app_id: int, db: DB, user: CurrentUser):
    return _pdf_response(*_cv_pdf(db, _get(db, app_id, user.id), user.id))


@router.get("/{app_id}/letter.pdf")
def letter_pdf(app_id: int, db: DB, user: CurrentUser):
    return _pdf_response(*_letter_pdf(db, _get(db, app_id, user.id), user.id))


@router.post("/{app_id}/send", response_model=sc.ApplicationOut)
def send_application(app_id: int, data: sc.SendIn, db: DB, user: CurrentUser):
    """Envoie la candidature par e-mail. Appelé uniquement quand l'utilisateur clique sur « Envoyer »."""
    app = _get(db, app_id, user.id)
    attachments: list[tuple[str, bytes]] = []
    if data.attach_cv:
        pdf, filename = _cv_pdf(db, app, user.id)
        attachments.append((filename, pdf))
    if data.attach_letter:
        pdf, filename = _letter_pdf(db, app, user.id)
        attachments.append((filename, pdf))
    fp = load_full_profile(db, user.id)
    try:
        send_mail(to=str(data.to), subject=data.subject, body=data.body, from_name=full_name(fp),
                  reply_to=fp.profile.email, attachments=attachments)
    except MailError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from e
    app.email_subject = data.subject
    _mark_sent(app, "email", str(data.to))
    db.commit()
    return _out(db, app)


@router.post("/{app_id}/mark-sent", response_model=sc.ApplicationOut)
def mark_sent(app_id: int, db: DB, user: CurrentUser, via: str = "manual"):
    """Candidature envoyée hors de l'app (site de l'entreprise, extension Chrome...)."""
    app = _get(db, app_id, user.id)
    _mark_sent(app, via if via in ("manual", "extension") else "manual")
    db.commit()
    return _out(db, app)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(app_id: int, db: DB, user: CurrentUser):
    db.delete(_get(db, app_id, user.id))
    db.commit()
