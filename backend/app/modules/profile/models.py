from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin

# Les dates de parcours sont stockées au format "AAAA-MM" (ou "AAAA"), la précision habituelle d'un CV.


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    first_name: Mapped[str] = mapped_column(String(100), default="")
    last_name: Mapped[str] = mapped_column(String(100), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    country: Mapped[str] = mapped_column(String(120), default="")
    nationality: Mapped[str] = mapped_column(String(120), default="")
    birth_date: Mapped[str] = mapped_column(String(10), default="")
    linkedin_url: Mapped[str] = mapped_column(String(300), default="")
    portfolio_url: Mapped[str] = mapped_column(String(300), default="")

    headline: Mapped[str] = mapped_column(String(200), default="")  # ex. "Développeur Full Stack"
    summary: Mapped[str] = mapped_column(Text, default="")

    # Aspirations (utilisées par le matching)
    desired_titles: Mapped[list] = mapped_column(JSON, default=list)
    desired_locations: Mapped[list] = mapped_column(JSON, default=list)
    remote_preference: Mapped[str] = mapped_column(String(20), default="any")  # onsite|hybrid|remote|any
    contract_types: Mapped[list] = mapped_column(JSON, default=list)
    languages: Mapped[list] = mapped_column(JSON, default=list)  # [{"name": "Anglais", "level": "C1"}]


class Skill(TimestampMixin, Base):
    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("user_id", "normalized", name="uq_skill_user_normalized"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    normalized: Mapped[str] = mapped_column(String(100), index=True)
    level: Mapped[str] = mapped_column(String(20), default="intermediate")  # beginner|intermediate|advanced|expert
    category: Mapped[str] = mapped_column(String(20), default="technical")  # technical|language|soft|managerial|other
    source: Mapped[str] = mapped_column(String(20), default="manual")  # manual|cv|suggested


class _TimelineMixin:
    start_date: Mapped[str] = mapped_column(String(7), default="")
    end_date: Mapped[str] = mapped_column(String(7), default="")
    current: Mapped[bool] = mapped_column(default=False)
    description: Mapped[str] = mapped_column(Text, default="")


class Experience(_TimelineMixin, TimestampMixin, Base):
    __tablename__ = "experiences"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    company: Mapped[str] = mapped_column(String(200), default="")
    location: Mapped[str] = mapped_column(String(200), default="")


class Education(_TimelineMixin, TimestampMixin, Base):
    __tablename__ = "educations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    school: Mapped[str] = mapped_column(String(200))
    degree: Mapped[str] = mapped_column(String(200), default="")
    field: Mapped[str] = mapped_column(String(200), default="")
    level: Mapped[str] = mapped_column(String(20), default="")  # bac|bac+2|bac+3|bac+5|doctorat
    grade: Mapped[str] = mapped_column(String(100), default="")  # mention


class Certificate(TimestampMixin, Base):
    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str] = mapped_column(String(200), default="")
    issued_date: Mapped[str] = mapped_column(String(7), default="")
    expiry_date: Mapped[str] = mapped_column(String(7), default="")
    url: Mapped[str] = mapped_column(String(300), default="")
