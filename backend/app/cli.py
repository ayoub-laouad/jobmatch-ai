"""Commandes utilitaires.

    python -m app.cli sync-jobs --query "data analyst"   # récupère des offres (à planifier chaque jour)
    python -m app.cli seed-demo                            # offres fictives pour une démo hors ligne
"""
import argparse
import json
from datetime import datetime, timedelta, timezone

from app.core.db import SessionLocal
from app.core.migrations import upgrade_database
from app.modules.jobs.service import sync_sources, upsert_raw_jobs
from app.modules.jobs.sources.base import RawJob

# Entreprises fictives : données de démonstration uniquement
DEMO_JOBS = [
    ("Développeur Full Stack React / Node.js", "Atlas Digital (démo)", "Casablanca", "CDI",
     "Vous rejoindrez l'équipe produit pour développer notre plateforme de paiement. Missions : développer des "
     "interfaces en React et TypeScript, concevoir des API REST avec Node.js et Express.js, modéliser les données "
     "dans PostgreSQL. Profil : Bac+5 en informatique, minimum 2 ans d'expérience, maîtrise de Git. "
     "La connaissance de Docker serait un plus. Esprit d'équipe et autonomie. Télétravail hybride."),
    ("Data Analyst", "Banque Horizon (démo)", "Rabat", "CDI",
     "Au sein de la direction Data, vous analysez l'activité commerciale. Compétences requises : SQL, Python, "
     "Pandas, Power BI, Excel avancé, statistiques. Bac+5 en statistique ou informatique, 1 an d'expérience minimum. "
     "Une expérience avec Airflow est appréciée. Rigueur et esprit d'analyse. Anglais professionnel."),
    ("Ingénieur Machine Learning", "Sahara AI Lab (démo)", "Casablanca", "CDI",
     "Conception de modèles de NLP pour l'arabe et le français. Python, PyTorch, Hugging Face, NLP, Docker. "
     "Expérience de 3 ans minimum en Machine Learning. Master ou doctorat. Connaissance de Kubernetes et AWS "
     "serait un plus. Télétravail partiel possible."),
    ("Stage PFE Développeur Mobile Flutter", "Medina Apps (démo)", "Marrakech", "Stage",
     "Stage de fin d'études de 6 mois. Développement d'une application mobile en Flutter et Firebase. "
     "Notions de REST API et Git. Étudiant Bac+5 en informatique. Autonomie et créativité."),
    ("Chef de projet digital", "Groupe Océan (démo)", "Tanger", "CDI",
     "Piloter les projets web de nos clients : gestion de projet, méthodes agiles (Scrum), Jira, relation client, "
     "suivi budgétaire. 4 ans d'expérience minimum. Bac+5 école de commerce ou d'ingénieurs. "
     "Une certification PMP est un atout. Leadership et communication."),
    ("Comptable confirmé", "Cabinet Amal (démo)", "Agadir", "CDI",
     "Tenue de la comptabilité générale, déclarations fiscales, préparation des bilans. Maîtrise d'Excel et de SAP. "
     "Bac+3 en comptabilité, 3 ans d'expérience. Rigueur."),
    ("Backend Engineer Python (Remote)", "Nordlight (démo)", "Remote, Europe", "Freelance",
     "Fully remote. Build and scale our APIs with Python, FastAPI and PostgreSQL. Experience with Redis, Docker and "
     "CI/CD. 3+ years of experience. Knowledge of Kafka is a plus. English required."),
    ("Consultant Cybersécurité junior", "SecuriMaroc (démo)", "Casablanca", "CDI",
     "Audit de sécurité, tests d'intrusion, sensibilisation. Compétences : cybersécurité, réseaux, Linux, Python. "
     "Bac+5, débutant accepté. Une certification CEH est un plus."),
]


def seed_demo() -> dict:
    now = datetime.now(timezone.utc)
    raws = [RawJob(source="demo", external_id=f"demo-{i}", url="", title=t, company=c, location=loc,
                   description_html=d, contract_type=ct, published_at=now - timedelta(days=i),
                   remote=("remote" in loc.lower()) or None)
            for i, (t, c, loc, ct, d) in enumerate(DEMO_JOBS)]
    with SessionLocal() as db:
        return upsert_raw_jobs(db, raws)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_sync = sub.add_parser("sync-jobs", help="Récupère des offres depuis les sources publiques")
    p_sync.add_argument("--query", default="")
    p_sync.add_argument("--limit", type=int, default=50)
    p_sync.add_argument("--sources", nargs="*", default=None)
    sub.add_parser("seed-demo", help="Ajoute des offres fictives de démonstration")
    args = parser.parse_args()

    upgrade_database()
    if args.cmd == "sync-jobs":
        with SessionLocal() as db:
            report = sync_sources(db, query=args.query, sources=args.sources, limit=args.limit)
    else:
        report = seed_demo()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
