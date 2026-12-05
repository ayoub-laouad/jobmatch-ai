from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Status = Literal["draft", "ready", "sent", "interview", "offer", "rejected", "withdrawn"]
Lang = Literal["fr", "en"]
Part = Literal["cv", "letter", "answers"]


class JobRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    company: str
    location: str
    url: str
    source: str


class ApplicationSummary(BaseModel):
    id: int
    status: Status
    job: JobRef
    score: int | None
    band: str | None
    sent_via: str
    sent_at: datetime | None
    follow_up_at: datetime | None
    follow_up_due: bool
    updated_at: datetime


class Answer(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(default="", max_length=3000)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: Status
    language: Lang
    job: JobRef
    email_subject: str
    cover_letter: str
    tailored_cv: dict
    answers: list[Answer]
    generated_by: str
    sent_via: str
    sent_to: str
    sent_at: datetime | None
    follow_up_at: datetime | None
    notes: str
    created_at: datetime
    updated_at: datetime
    contact_email: str = ""
    warning: str = ""


class CreateApplicationIn(BaseModel):
    job_id: int
    generate: bool = True
    language: Lang | None = None  # par défaut : langue de l'offre


class GenerateIn(BaseModel):
    parts: list[Part] = Field(default_factory=lambda: ["cv", "letter", "answers"], min_length=1)
    language: Lang | None = None
    questions: list[str] | None = Field(default=None, max_length=10)


class ApplicationUpdate(BaseModel):
    status: Status | None = None
    language: Lang | None = None
    email_subject: str | None = Field(default=None, max_length=200)
    cover_letter: str | None = Field(default=None, max_length=8000)
    tailored_cv: dict | None = None
    answers: list[Answer] | None = Field(default=None, max_length=15)
    notes: str | None = Field(default=None, max_length=5000)
    follow_up_at: datetime | None = None


class SendIn(BaseModel):
    to: EmailStr
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=20, max_length=8000)
    attach_cv: bool = True
    attach_letter: bool = True
