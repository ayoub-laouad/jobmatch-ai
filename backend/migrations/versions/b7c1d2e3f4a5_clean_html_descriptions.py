"""Nettoie les descriptions d'offres restées en HTML (HTML échappé par certaines sources).

Revision ID: b7c1d2e3f4a5
Revises: 23f17eca426c
Create Date: 2026-12-03
"""
import sqlalchemy as sa
from alembic import op

from app.modules.jobs.analysis import html_to_text, looks_like_html

revision = "b7c1d2e3f4a5"
down_revision = "23f17eca426c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    jobs = sa.table("jobs", sa.column("id", sa.Integer), sa.column("description", sa.Text),
                    sa.column("embedding", sa.JSON))
    rows = conn.execute(sa.select(jobs.c.id, jobs.c.description)).all()
    for job_id, description in rows:
        if description and (looks_like_html(description) or "&lt;" in description):
            conn.execute(jobs.update().where(jobs.c.id == job_id)
                         .values(description=html_to_text(description), embedding=None))


def downgrade() -> None:
    pass  # nettoyage de données : rien à défaire
