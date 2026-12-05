import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Level = Literal["beginner", "intermediate", "advanced", "expert"]
Category = Literal["technical", "language", "soft", "managerial", "other"]
_DATE_RE = re.compile(r"^\d{4}(-(0[1-9]|1[0-2]))?$")


def _check_date(v: str) -> str:
    v = (v or "").strip()
    if v and not _DATE_RE.match(v):
        raise ValueError("Format de date attendu : AAAA-MM ou AAAA")
    return v


class _Timeline(BaseModel):
    start_date: str = ""
    end_date: str = ""
    current: bool = False
    description: str = Field(default="", max_length=5000)

    _v_start = field_validator("start_date")(_check_date)
    _v_end = field_validator("end_date")(_check_date)

    @model_validator(mode="after")
    def _chronology(self):
        if self.current:
            self.end_date = ""
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("La date de fin doit être postérieure à la date de début")
        return self


class ProfileIn(BaseModel):
    first_name: str = Field(default="", max_length=100)
    last_name: str = Field(default="", max_length=100)
    email: str = Field(default="", max_length=255)
    phone: str = Field(default="", max_length=40)
    city: str = Field(default="", max_length=120)
    country: str = Field(default="", max_length=120)
    nationality: str = Field(default="", max_length=120)
    birth_date: str = Field(default="", max_length=10)
    linkedin_url: str = Field(default="", max_length=300)
    portfolio_url: str = Field(default="", max_length=300)
    headline: str = Field(default="", max_length=200)
    summary: str = Field(default="", max_length=5000)
    desired_titles: list[str] = Field(default_factory=list, max_length=10)
    desired_locations: list[str] = Field(default_factory=list, max_length=10)
    remote_preference: Literal["onsite", "hybrid", "remote", "any"] = "any"
    contract_types: list[str] = Field(default_factory=list, max_length=10)
    languages: list[dict] = Field(default_factory=list, max_length=20)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        if v and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("Adresse e-mail invalide")
        return v.strip().lower()

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        if v and not re.match(r"^\+?[\d\s().\-]{6,20}$", v):
            raise ValueError("Numéro de téléphone invalide")
        return v.strip()


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)
    email: str = ""
    phone: str = ""


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    level: Level = "intermediate"
    category: Category | None = None  # déduite du référentiel si absente


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    level: str
    category: str
    source: str


class ExperienceIn(_Timeline):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=200)


class ExperienceOut(ExperienceIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class EducationIn(_Timeline):
    school: str = Field(min_length=1, max_length=200)
    degree: str = Field(default="", max_length=200)
    field: str = Field(default="", max_length=200)
    level: Literal["", "bac", "bac+2", "bac+3", "bac+5", "doctorat"] = ""
    grade: str = Field(default="", max_length=100)


class EducationOut(EducationIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CertificateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    issuer: str = Field(default="", max_length=200)
    issued_date: str = ""
    expiry_date: str = ""
    url: str = Field(default="", max_length=300)

    _v_i = field_validator("issued_date")(_check_date)
    _v_e = field_validator("expiry_date")(_check_date)


class CertificateOut(CertificateIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class FullProfileOut(BaseModel):
    profile: ProfileOut
    skills: list[SkillOut]
    experiences: list[ExperienceOut]
    education: list[EducationOut]
    certificates: list[CertificateOut]
    completeness: int  # 0-100
    years_of_experience: float


class SkillSuggestion(BaseModel):
    name: str
    category: str
    reason: str
