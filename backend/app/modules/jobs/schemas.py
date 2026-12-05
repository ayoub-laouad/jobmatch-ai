from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CriterionOut(BaseModel):
    key: str
    label: str
    score: float
    weight: float
    detail: str


class MatchSummary(BaseModel):
    score: int
    band: str
    missing_count: int
    top_missing: list[str]


class MatchDetail(BaseModel):
    score: int
    band: str
    semantic_mode: str
    criteria: list[CriterionOut]
    matched_skills: list[dict]
    missing_skills: list[dict]


class JobCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    title: str
    company: str
    location: str
    remote: str
    contract_type: str
    salary: str
    published_at: datetime | None
    created_at: datetime
    required_skills: list[str]
    is_imported: bool = False
    match: MatchSummary | None = None


class JobDetail(JobCard):
    url: str
    description: str
    nice_to_have_skills: list[str]
    soft_skills: list[str]
    missions: list[str]
    experience_min_years: float | None
    education_level: str
    summary: str
    analyzed_by: str
    match_detail: MatchDetail | None = None


class JobPage(BaseModel):
    items: list[JobCard]
    total: int
    page: int
    page_size: int


class ImportJobIn(BaseModel):
    text: str = Field(min_length=50, max_length=30000, description="Texte complet de l'offre (copié-collé)")
    title: str = Field(default="", max_length=300)
    company: str = Field(default="", max_length=300)
    location: str = Field(default="", max_length=300)
    url: str = Field(default="", max_length=1000)


class SyncIn(BaseModel):
    query: str = Field(default="", max_length=100)
    sources: list[str] | None = None
    limit: int = Field(default=50, ge=1, le=200)
