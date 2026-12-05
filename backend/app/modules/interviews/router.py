from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from app.modules.applications.service import detect_language
from app.modules.auth.deps import DB, CurrentUser
from app.modules.interviews.models import InterviewSession
from app.modules.interviews.service import (
    build_questions,
    closing_turn,
    evaluate,
    new_question,
    summarize,
    take_turn,
)
from app.modules.jobs.models import Job
from app.modules.profile.service import load_full_profile

router = APIRouter(prefix="/interviews", tags=["interviews"])
MAX_FOLLOW_UPS = 2  # relances par entretien, pour garder une durée raisonnable


class StartIn(BaseModel):
    job_id: int | None = None
    role: str = Field(default="", max_length=300)
    company: str = Field(default="", max_length=300)
    count: int = Field(default=6, ge=3, le=12)
    language: Literal["fr", "en"] | None = None
    interviewer: Literal["hr", "tech", "mixed"] = "mixed"

    @model_validator(mode="after")
    def _target(self):
        if not self.job_id and not self.role.strip():
            raise ValueError("Choisis une offre ou indique le poste visé")
        return self


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=6000)
    allow_follow_up: bool = False  # mode oral : le recruteur peut relancer avec une question supplémentaire


class TurnIn(BaseModel):
    utterance: str = Field(min_length=1, max_length=6000)
    allow_follow_up: bool = True


class ClosingIn(BaseModel):
    utterance: str = Field(min_length=1, max_length=3000)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int | None
    role: str
    company: str
    language: str
    interviewer: str
    status: str
    questions: list[dict]
    overall_score: float | None
    summary: dict
    generated_by: str
    created_at: datetime
    warning: str = ""


class SessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int | None
    role: str
    company: str
    status: str
    overall_score: float | None
    answered: int = 0
    total: int = 0
    created_at: datetime


def _get(db, session_id: int, user_id: int) -> InterviewSession:
    s = db.get(InterviewSession, session_id)
    if s is None or s.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Simulation introuvable")
    return s


def _job(db, session: InterviewSession) -> Job | None:
    return db.get(Job, session.job_id) if session.job_id else None


def _out(s: InterviewSession, warning: str = "") -> SessionOut:
    out = SessionOut.model_validate(s)
    out.warning = warning
    return out


@router.get("", response_model=list[SessionSummary])
def list_sessions(db: DB, user: CurrentUser):
    rows = db.scalars(select(InterviewSession).where(InterviewSession.user_id == user.id)
                      .order_by(InterviewSession.created_at.desc()))
    out = []
    for s in rows:
        item = SessionSummary.model_validate(s)
        item.total = len(s.questions)
        item.answered = sum(1 for q in s.questions if q.get("score") is not None)
        out.append(item)
    return out


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def start(data: StartIn, db: DB, user: CurrentUser):
    job = None
    if data.job_id:
        job = db.get(Job, data.job_id)
        if job is None or (job.imported_by is not None and job.imported_by != user.id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Offre introuvable")
    role = data.role.strip() or job.title
    company = data.company.strip() or (job.company if job else "")
    lang = data.language or (detect_language(f"{job.title}\n{job.description}") if job else "fr")
    fp = load_full_profile(db, user.id)
    questions, by, warning = build_questions(fp, job, role, company, data.count, lang, data.interviewer)
    session = InterviewSession(user_id=user.id, job_id=job.id if job else None, role=role, company=company,
                               language=lang, interviewer=data.interviewer, questions=questions, generated_by=by)
    db.add(session)
    db.commit()
    return _out(session, warning)


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, db: DB, user: CurrentUser):
    return _out(_get(db, session_id, user.id))


@router.post("/{session_id}/questions/{question_id}/answer", response_model=SessionOut)
def answer(session_id: int, question_id: str, data: AnswerIn, db: DB, user: CurrentUser):
    s = _get(db, session_id, user.id)
    q = next((q for q in s.questions if q["id"] == question_id), None)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question introuvable")
    result, warning = evaluate(load_full_profile(db, user.id), _job(db, s), s.role, s.company, q,
                               data.answer.strip(), s.language)
    follow_up_text = result.pop("follow_up", "")
    q.update(answer=data.answer.strip(), **result)
    if data.allow_follow_up:
        _maybe_follow_up(s, q, follow_up_text)
    flag_modified(s, "questions")  # liste JSON modifiée en place
    db.commit()
    return _out(s, warning)


def _maybe_follow_up(s: InterviewSession, q: dict, text: str) -> None:
    """Insère une question de relance juste après q (une par question, MAX_FOLLOW_UPS par entretien)."""
    if not text or q.get("follow_up"):
        return
    idx = s.questions.index(q)
    already_followed = idx + 1 < len(s.questions) and s.questions[idx + 1].get("follow_up")
    if already_followed or sum(1 for x in s.questions if x.get("follow_up")) >= MAX_FOLLOW_UPS:
        return
    s.questions.insert(idx + 1, new_question({"type": q["type"], "question": text,
                                              "expected_points": q.get("improvements", [])[:3]}, follow_up=True))


class TurnOut(BaseModel):
    intent: str
    say: str
    final: bool
    session: SessionOut


@router.post("/{session_id}/questions/{question_id}/turn", response_model=TurnOut)
def turn(session_id: int, question_id: str, data: TurnIn, db: DB, user: CurrentUser):
    """Mode oral : interprète ce que dit le candidat (réponse, incompréhension, question...) et répond comme un recruteur."""
    s = _get(db, session_id, user.id)
    q = next((q for q in s.questions if q["id"] == question_id), None)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question introuvable")
    if q.get("score") is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette question a déjà été traitée")
    utterance = data.utterance.strip()
    result, warning = take_turn(load_full_profile(db, user.id), _job(db, s), s.role, s.company, s.interviewer, q,
                                utterance, s.language)
    turns = q.setdefault("turns", [])
    if result["final"]:
        answer_text = " ".join([t["text"] for t in turns if t["who"] == "candidate"
                                and t.get("intent") in ("answer", "dont_know")] + [utterance])
    turns.append({"who": "candidate", "text": utterance, "intent": result["intent"]})
    if result["say"]:
        turns.append({"who": "interviewer", "text": result["say"]})
    if result["intent"] == "dont_know" and not result["final"]:
        q["hints"] = q.get("hints", 0) + 1
    if result["final"]:
        q.update(answer=answer_text, **{k: result[k] for k in ("score", "feedback", "strengths", "improvements",
                                                                 "improved_answer", "reaction") if k in result})
        if data.allow_follow_up:
            _maybe_follow_up(s, q, result.get("follow_up", ""))
    flag_modified(s, "questions")
    db.commit()
    return TurnOut(intent=result["intent"], say=result["say"], final=result["final"], session=_out(s, warning))


@router.post("/{session_id}/closing")
def closing(session_id: int, data: ClosingIn, db: DB, user: CurrentUser):
    """Fin d'entretien : « Avez-vous des questions ? »."""
    s = _get(db, session_id, user.id)
    done, say = closing_turn(_job(db, s), s.role, s.company, data.utterance.strip(), s.language)
    return {"done": done, "say": say}


@router.post("/{session_id}/finish", response_model=SessionOut)
def finish(session_id: int, db: DB, user: CurrentUser):
    s = _get(db, session_id, user.id)
    if not any(q.get("score") is not None for q in s.questions):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Réponds au moins à une question avant le bilan")
    s.overall_score, s.summary = summarize(s.questions, s.language)
    s.status = "completed"
    db.commit()
    return _out(s)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, db: DB, user: CurrentUser):
    db.delete(_get(db, session_id, user.id))
    db.commit()
