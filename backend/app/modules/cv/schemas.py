"""Brouillon de profil issu d'un CV. Validation tolérante : on nettoie plutôt que de rejeter."""
from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

_DATE = re.compile(r"(\d{4})(?:[-/.](\d{1,2}))?")
_LEVELS = {"beginner", "intermediate", "advanced", "expert"}
_CATEGORIES = {"technical", "language", "soft", "managerial", "other"}
_EDU = {"bac", "bac+2", "bac+3", "bac+5", "doctorat"}


def _clean_date(v) -> str:
    """'03/2021', '2021-3', '2021' -> '2021-03' / '2021' ; sinon ''."""
    if not v:
        return ""
    s = str(v)
    m = re.search(r"(\d{1,2})[-/.](\d{4})", s)  # MM/AAAA
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    m = _DATE.search(s)
    if not m:
        return ""
    year, month = m.group(1), m.group(2)
    if month and 1 <= int(month) <= 12:
        return f"{year}-{int(month):02d}"
    return year


def _s(v) -> str:
    return "" if v is None else str(v).strip()


class _Str(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _none_to_str(cls, v, info):
        if info.field_name in {"current"}:
            return bool(v)
        return _s(v) if not isinstance(v, (list, dict, bool)) else v


class CVDraft(BaseModel):
    class PersonalDraft(_Str):
        first_name: str = Field(default="", max_length=100)
        last_name: str = Field(default="", max_length=100)
        email: str = Field(default="", max_length=255)
        phone: str = Field(default="", max_length=40)
        city: str = Field(default="", max_length=120)
        country: str = Field(default="", max_length=120)
        linkedin_url: str = Field(default="", max_length=300)
        portfolio_url: str = Field(default="", max_length=300)
        headline: str = Field(default="", max_length=200)
        summary: str = Field(default="", max_length=5000)

    class SkillDraft(_Str):
        name: str = Field(min_length=1, max_length=100)
        level: str = "intermediate"
        category: str = "other"

        @field_validator("level", mode="after")
        @classmethod
        def _lvl(cls, v):
            return v if v in _LEVELS else "intermediate"

        @field_validator("category", mode="after")
        @classmethod
        def _cat(cls, v):
            return v if v in _CATEGORIES else "other"

    class _TimelineDraft(_Str):
        start_date: str = ""
        end_date: str = ""
        current: bool = False
        description: str = Field(default="", max_length=5000)

        @field_validator("start_date", "end_date", mode="after")
        @classmethod
        def _d(cls, v):
            return _clean_date(v)

    class ExperienceDraft(_TimelineDraft):
        title: str = Field(min_length=1, max_length=200)
        company: str = Field(default="", max_length=200)
        location: str = Field(default="", max_length=200)

    class EducationDraft(_TimelineDraft):
        school: str = Field(min_length=1, max_length=200)
        degree: str = Field(default="", max_length=200)
        field: str = Field(default="", max_length=200)
        level: str = ""
        grade: str = Field(default="", max_length=100)

        @field_validator("level", mode="after")
        @classmethod
        def _lvl(cls, v):
            v = v.lower().replace(" ", "")
            return v if v in _EDU else ""

    class CertificateDraft(_Str):
        name: str = Field(min_length=1, max_length=200)
        issuer: str = Field(default="", max_length=200)
        issued_date: str = ""
        expiry_date: str = ""
        url: str = Field(default="", max_length=300)

        @field_validator("issued_date", "expiry_date", mode="after")
        @classmethod
        def _d(cls, v):
            return _clean_date(v)

    class LanguageDraft(_Str):
        name: str = Field(min_length=1, max_length=50)
        level: str = Field(default="", max_length=20)

    personal: PersonalDraft = Field(default_factory=PersonalDraft)
    skills: list[SkillDraft] = Field(default_factory=list)
    experiences: list[ExperienceDraft] = Field(default_factory=list)
    education: list[EducationDraft] = Field(default_factory=list)
    certificates: list[CertificateDraft] = Field(default_factory=list)
    languages: list[LanguageDraft] = Field(default_factory=list)
    method: str = "rules"  # llm|rules
    warnings: list[str] = Field(default_factory=list)


class CVApplyIn(BaseModel):
    """Ce que l'utilisateur a validé dans le brouillon (révision manuelle obligatoire, CDCF 4.1.5)."""
    personal: CVDraft.PersonalDraft = Field(default_factory=CVDraft.PersonalDraft)
    skills: list[CVDraft.SkillDraft] = Field(default_factory=list)
    experiences: list[CVDraft.ExperienceDraft] = Field(default_factory=list)
    education: list[CVDraft.EducationDraft] = Field(default_factory=list)
    certificates: list[CVDraft.CertificateDraft] = Field(default_factory=list)
    languages: list[CVDraft.LanguageDraft] = Field(default_factory=list)
    overwrite_personal: bool = False  # False : ne remplit que les champs vides du profil
