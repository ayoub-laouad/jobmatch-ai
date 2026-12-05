"""Importe tous les modèles pour qu'Alembic les voie (autogenerate)."""
from app.core.db import Base  # noqa: F401
from app.modules.applications.models import Application  # noqa: F401
from app.modules.auth.models import User  # noqa: F401
from app.modules.interviews.models import InterviewSession  # noqa: F401
from app.modules.jobs.models import Job  # noqa: F401
from app.modules.profile.models import Certificate, Education, Experience, Profile, Skill  # noqa: F401
