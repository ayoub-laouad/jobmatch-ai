from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class Job(TimestampMixin, Base):
    """Offre d'emploi normalisée, quelle que soit sa source (CDCF 4.2)."""
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(30), index=True)  # arbeitnow|remotive|adzuna|manual
    external_id: Mapped[str] = mapped_column(String(200), default="")
    url: Mapped[str] = mapped_column(String(1000), default="")
    # Empreinte de déduplication : même poste + même entreprise + même ville = même offre
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Offre importée à la main par un utilisateur : visible par lui seul
    imported_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(300))
    company: Mapped[str] = mapped_column(String(300), default="")
    location: Mapped[str] = mapped_column(String(300), default="")
    remote: Mapped[str] = mapped_column(String(20), default="unknown")  # onsite|hybrid|remote|unknown
    contract_type: Mapped[str] = mapped_column(String(50), default="")
    salary: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    # Analyse de l'offre (CDCF 4.4.1) : par règles, puis enrichie par le LLM si disponible
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    nice_to_have_skills: Mapped[list] = mapped_column(JSON, default=list)
    soft_skills: Mapped[list] = mapped_column(JSON, default=list)
    missions: Mapped[list] = mapped_column(JSON, default=list)
    experience_min_years: Mapped[float | None] = mapped_column(Float)
    education_level: Mapped[str] = mapped_column(String(20), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    analyzed_by: Mapped[str] = mapped_column(String(10), default="rules")  # rules|llm

    # Vecteur sémantique mis en cache (liste de floats) + modèle utilisé
    embedding: Mapped[list | None] = mapped_column(JSON)
    embedding_model: Mapped[str] = mapped_column(String(200), default="")
