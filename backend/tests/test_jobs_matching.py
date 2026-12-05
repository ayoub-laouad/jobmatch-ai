from datetime import datetime, timezone

from app.core.db import SessionLocal
from app.modules.ai.llm import extract_json
from app.modules.jobs import analysis
from app.modules.jobs.service import upsert_raw_jobs
from app.modules.jobs.sources import connectors
from app.modules.jobs.sources.base import RawJob
from tests.conftest import JOB_TEXT


def test_rules_analysis_extracts_structure():
    a = analysis.analyze_rules("Développeur Full Stack", JOB_TEXT)
    assert {"React", "TypeScript", "Node.js", "PostgreSQL", "Git", "REST API"} <= set(a["required_skills"])
    assert {"Docker", "Kubernetes"} <= set(a["nice_to_have_skills"])
    assert "Docker" not in a["required_skills"]
    assert {"Travail en équipe", "Autonomie"} <= set(a["soft_skills"])
    assert a["experience_min_years"] == 2
    assert a["education_level"] == "bac+5"
    assert a["remote"] == "hybrid" and a["contract_type"] == "CDI"


def test_html_to_text():
    t = analysis.html_to_text("<h2>Profil</h2><ul><li>Python</li><li>SQL &amp; NoSQL</li></ul><script>x()</script>")
    assert "• Python" in t and "SQL & NoSQL" in t and "x()" not in t


def _setup_profile(client, h, skills, **profile):
    client.put("/api/profile", headers=h, json=profile)
    for name, level in skills:
        client.post("/api/profile/skills", headers=h, json={"name": name, "level": level})


def test_import_and_match_strong_vs_weak(client, auth):
    _setup_profile(client, auth, [("React", "advanced"), ("TypeScript", "advanced"), ("Node.js", "advanced"),
                                  ("PostgreSQL", "intermediate"), ("Git", "advanced"), ("REST API", "advanced")],
                   city="Casablanca", headline="Développeur Full Stack", desired_titles=["Développeur Full Stack"])
    client.post("/api/profile/experiences", headers=auth,
                json={"title": "Développeur Full Stack", "start_date": "2021-01", "end_date": "2024-01"})
    client.post("/api/profile/education", headers=auth, json={"school": "INSEA", "level": "bac+5"})

    r = client.post("/api/jobs/import", headers=auth, json={"text": JOB_TEXT, "company": "TechCorp",
                                                            "location": "Casablanca"})
    assert r.status_code == 201, r.text
    job = r.json()
    m = job["match_detail"]
    assert job["match"]["score"] > 70 and m["band"] == "strong"
    assert {c["key"] for c in m["criteria"]} >= {"required_skills", "nice_skills", "experience", "education", "location"}
    assert abs(sum(c["weight"] for c in m["criteria"]) - 100) < 0.5
    missing = {x["name"]: x["importance"] for x in m["missing_skills"]}
    assert missing.get("Docker") == "souhaitable" and missing.get("Kubernetes") == "souhaitable"
    assert m["missing_skills"][0]["resources"][0]["url"].startswith("https://")

    # Un profil sans rapport obtient un score faible sur la même offre
    weak = client.post("/api/auth/register", json={"email": "compta@test.ma", "password": "motdepasse123"}).json()
    hw = {"Authorization": f"Bearer {weak['access_token']}"}
    _setup_profile(client, hw, [("Comptabilité", "expert"), ("Fiscalité", "advanced")], city="Agadir")
    # l'offre importée est privée : l'autre utilisateur ne la voit pas
    assert client.get(f"/api/jobs/{job['id']}", headers=hw).status_code == 404
    r2 = client.post("/api/jobs/import", headers=hw, json={"text": JOB_TEXT, "location": "Casablanca"})
    assert r2.json()["match"]["score"] < 40 and r2.json()["match"]["band"] == "weak"
    crit = {x["name"]: x["importance"] for x in r2.json()["match_detail"]["missing_skills"]}
    assert crit["React"] == "critique"


def test_implied_skill_gives_partial_credit(client, auth):
    _setup_profile(client, auth, [("Django", "advanced")])
    job = client.post("/api/jobs/import", headers=auth, json={
        "text": "Développeur Python confirmé. Compétences requises : Python, SQL. " * 2}).json()
    matched = {x["name"]: x["how"] for x in job["match_detail"]["matched_skills"]}
    assert matched.get("Python") == "déduite"


def test_dedup_and_listing(client, auth):
    now = datetime.now(timezone.utc)
    raws = [RawJob(source="arbeitnow", external_id="a1", url="https://x/1", title="Data Engineer",
                   company="Acme GmbH", location="Berlin", description_html="<p>Python, Airflow, SQL</p>",
                   published_at=now),
            RawJob(source="remotive", external_id="r9", url="https://y/9", title="Data Engineer",
                   company="Acme GmbH", location="Berlin, Germany", description_html="Python", published_at=now)]
    with SessionLocal() as db:
        rep = upsert_raw_jobs(db, raws)
    assert rep == {"created": 1, "duplicates": 1}
    page = client.get("/api/jobs", headers=auth, params={"q": "data engineer"}).json()
    assert page["total"] >= 1 and page["items"][0]["match"] is not None
    assert "Airflow" in page["items"][0]["required_skills"]
    sources = {s["name"]: s for s in client.get("/api/jobs/sources", headers=auth).json()}
    assert sources["adzuna"]["available"] is False and sources["arbeitnow"]["count"] >= 1


def test_connectors_normalize_payloads(monkeypatch):
    def fake_get(url, params=None):
        if "arbeitnow" in url:
            return {"data": [{"slug": "dev-1", "company_name": "Tretmann", "title": "Python Developer",
                              "description": "<p>Python & Django</p>", "remote": True, "url": "https://a/dev-1",
                              "tags": ["Python"], "job_types": ["full time"], "location": "Berlin",
                              "created_at": 1796070639}]} if params["page"] == 1 else {"data": []}
        return {"jobs": [{"id": 42, "url": "https://r/42", "title": "Backend Engineer", "company_name": "Remote Co",
                          "job_type": "full_time", "publication_date": "2026-11-30T10:00:00",
                          "candidate_required_location": "Worldwide", "salary": "", "description": "<b>Go</b>",
                          "tags": ["golang"]}]}
    monkeypatch.setattr(connectors, "_get", fake_get)
    monkeypatch.setattr(connectors, "_PAUSE_BETWEEN_PAGES", 0)
    a = connectors.ArbeitnowSource().fetch("python", 10)
    assert len(a) == 1 and a[0].remote and a[0].published_at.year == 2026
    assert connectors.ArbeitnowSource().fetch("java", 10) == []
    r = connectors.RemotiveSource().fetch("", 10)
    assert r[0].external_id == "42" and r[0].contract_type == "full time" and r[0].location == "Worldwide"


def test_sync_reports_errors_per_source(client, auth, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("réseau indisponible")
    monkeypatch.setattr(connectors, "_get", boom)
    rep = client.post("/api/jobs/sync", headers=auth, json={"sources": ["remotive", "adzuna"]}).json()
    assert "error" in rep["remotive"] and "skipped" in rep["adzuna"]


def test_extract_json_variants():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('Voici :\n```json\n{"a": 2}\n```') == {"a": 2}
    assert extract_json('blabla {"a": {"b": 3}} fin') == {"a": {"b": 3}}


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["llm"]["configured"] is False


def test_languages_and_experience_mentions_count(client, auth):
    client.put("/api/profile", headers=auth, json={"languages": [{"name": "Arabe", "level": "natif"}]})
    client.post("/api/profile/experiences", headers=auth, json={
        "title": "Développeur", "description": "Déploiement des services avec Docker"})
    job = client.post("/api/jobs/import", headers=auth, json={
        "text": "Poste de développeur. Compétences requises : Arabe, Docker, Kotlin. " * 2}).json()
    matched = {x["name"]: x["how"] for x in job["match_detail"]["matched_skills"]}
    assert matched.get("Arabe") == "profil"  # langue déclarée
    assert matched.get("Docker") == "déduite"  # citée dans une expérience
    assert {x["name"] for x in job["match_detail"]["missing_skills"]} == {"Kotlin"}


def test_escaped_html_is_cleaned():
    raw = "&lt;div&gt;&lt;p&gt;&lt;strong&gt;Welcome&lt;/strong&gt;&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;/ul&gt;&lt;/div&gt;"
    text = analysis.html_to_text(raw)
    assert "<" not in text and "Welcome" in text and "• Python" in text


def test_migration_cleans_existing_descriptions(tmp_path):
    import sqlite3

    from alembic import command

    from app.core.migrations import alembic_config, upgrade_database

    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    command.upgrade(alembic_config(url), "23f17eca426c")
    con = sqlite3.connect(tmp_path / "m.db")
    con.execute("insert into jobs (source, external_id, url, fingerprint, title, company, location, remote, contract_type,"
                " salary, description, required_skills, nice_to_have_skills, soft_skills, missions, education_level,"
                " summary, analyzed_by, embedding_model, created_at, updated_at)"
                " values ('arbeitnow','x','','fp1','T','C','L','unknown','','',"
                " '<div><p><strong>Hello</strong></p></div>','[]','[]','[]','[]','','','rules','',"
                " '2026-12-01', '2026-12-01')")
    con.commit()
    upgrade_database(url)
    assert con.execute("select description from jobs").fetchone()[0] == "Hello"
