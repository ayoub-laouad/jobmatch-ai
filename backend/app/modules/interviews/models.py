from sqlalchemy import JSON, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class InterviewSession(TimestampMixin, Base):
    """Simulation d'entretien (CDCF 4.5) : questions générées, réponses évaluées, bilan."""
    __tablename__ = "interview_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), index=True)
    role: Mapped[str] = mapped_column(String(300))  # poste visé (titre de l'offre ou saisi librement)
    company: Mapped[str] = mapped_column(String(300), default="")
    language: Mapped[str] = mapped_column(String(5), default="fr")
    interviewer: Mapped[str] = mapped_column(String(10), default="mixed", server_default="mixed")  # hr|tech|mixed
    status: Mapped[str] = mapped_column(String(20), default="in_progress")  # in_progress|completed
    # [{"id", "type", "question", "expected_points", "answer", "score", "feedback", "strengths",
    #   "improvements", "improved_answer", "reaction", "follow_up"}]  follow_up : question de relance insérée
    questions: Mapped[list] = mapped_column(JSON, default=list)
    overall_score: Mapped[float | None] = mapped_column(Float)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_by: Mapped[str] = mapped_column(String(10), default="")  # llm|rules
