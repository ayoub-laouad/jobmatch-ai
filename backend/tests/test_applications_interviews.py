import json
import smtplib

import pytest

from app.core.config import get_settings
from app.modules.ai import llm
from app.modules.applications.service import detect_language, find_contact_email
from tests.conftest import JOB_TEXT


@pytest.fixture
def candidate(client, auth):
    client.put("/api/profile", headers=auth, json={
        "first_name": "Ayoub", "last_name": "LAOUAD", "email": "ayoub@test.ma", "phone": "+212 600 000 000",
        "city": "Rabat", "country": "Maroc", "headline": "Développeur Full Stack",
        "languages": [{"name": "Français", "level": "C1"}, {"name": "Arabe", "level": "natif"}]})
    for n, lvl in [("React", "advanced"), ("TypeScript", "advanced"), ("Node.js", "intermediate"),
                   ("PostgreSQL", "intermediate"), ("Git", "advanced"), ("Python", "advanced")]:
        client.post("/api/profile/skills", headers=auth, json={"name": n, "level": lvl})
    client.post("/api/profile/experiences", headers=auth, json={
        "title": "Développeur Full Stack", "company": "Acme", "start_date": "2024-02", "end_date": "2025-06",
        "description": "Développement d'une plateforme React et Node.js.\nMise en place d'une API REST.\n"
                       "Déploiement avec Docker."})
    client.post("/api/profile/education", headers=auth, json={
        "school": "INSEA", "degree": "Master", "field": "Systèmes intelligents", "level": "bac+5",
        "start_date": "2024", "end_date": "2026"})
    job = client.post("/api/jobs/import", headers=auth, json={
        "text": JOB_TEXT + "\nEnvoyez votre candidature à recrutement@techcorp.ma (pas à noreply@techcorp.ma).",
        "company": "TechCorp", "location": "Casablanca"}).json()
    return auth, job


def test_helpers():
    assert detect_language(JOB_TEXT) == "fr"
    assert detect_language("We are looking for a backend engineer to join our team and you will build APIs") == "en"
    assert find_contact_email("Écrire à noreply@x.ma ou à jobs@acme.ma.") == "jobs@acme.ma"


def test_create_application_rules_mode(client, candidate):
    h, job = candidate
    r = client.post("/api/applications", headers=h, json={"job_id": job["id"]})
    assert r.status_code == 201, r.text
    app = r.json()
    assert app["status"] == "ready" and app["generated_by"] == "rules" and app["language"] == "fr"
    assert app["contact_email"] == "recrutement@techcorp.ma"
    cv = app["tailored_cv"]
    # compétences demandées par l'offre en premier (dans l'ordre de l'offre), Python (non demandé) après
    assert cv["skills"][:5] == [s for s in job["required_skills"] if s in cv["skills"]][:5]
    assert cv["skills"].index("Python") >= 5
    assert cv["experiences"][0]["company"] == "Acme" and len(cv["experiences"][0]["bullets"]) == 3
    assert "TechCorp" in app["cover_letter"] and "Ayoub LAOUAD" in app["cover_letter"]
    assert len(app["answers"]) == 4 and all(a["answer"] for a in app["answers"])
    # idempotent : une seule candidature par offre
    again = client.post("/api/applications", headers=h, json={"job_id": job["id"]})
    assert again.status_code == 200 and again.json()["id"] == app["id"]


def test_pdfs_are_generated(client, candidate):
    h, job = candidate
    app = client.post("/api/applications", headers=h, json={"job_id": job["id"]}).json()
    for kind in ("cv", "letter"):
        r = client.get(f"/api/applications/{app['id']}/{kind}.pdf", headers=h)
        assert r.status_code == 200 and r.content.startswith(b"%PDF")
        assert "TechCorp" in r.headers["content-disposition"]


def test_update_status_and_follow_up(client, candidate):
    h, job = candidate
    app = client.post("/api/applications", headers=h, json={"job_id": job["id"]}).json()
    r = client.patch(f"/api/applications/{app['id']}", headers=h,
                     json={"status": "sent", "notes": "Envoyée sur le site", "cover_letter": "Bonjour"})
    out = r.json()
    assert out["status"] == "sent" and out["sent_via"] == "manual" and out["follow_up_at"]
    assert out["cover_letter"] == "Bonjour"
    listing = client.get("/api/applications", headers=h).json()
    assert listing[0]["status"] == "sent" and listing[0]["follow_up_due"] is False
    assert listing[0]["score"] is not None


def test_send_email_with_attachments(client, candidate, monkeypatch):
    h, job = candidate
    app = client.post("/api/applications", headers=h, json={"job_id": job["id"]}).json()
    payload = {"to": "recrutement@techcorp.ma", "subject": "Candidature", "body": "Bonjour, veuillez trouver ci-joint."}
    assert client.post(f"/api/applications/{app['id']}/send", headers=h, json=payload).status_code == 502  # non configuré

    s = get_settings()
    monkeypatch.setattr(s, "smtp_user", "moi@gmail.com")
    monkeypatch.setattr(s, "smtp_password", "app-password")
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent["host"] = host

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            pass

        def login(self, user, pwd):
            sent["login"] = user

        def send_message(self, msg):
            sent["to"] = msg["To"]
            sent["files"] = [p.get_filename() for p in msg.iter_attachments()]

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    r = client.post(f"/api/applications/{app['id']}/send", headers=h, json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "sent" and r.json()["sent_via"] == "email"
    assert sent["to"] == "recrutement@techcorp.ma" and len(sent["files"]) == 2
    assert sent["files"][0].startswith("CV Ayoub LAOUAD")


def test_llm_cannot_invent_skills_or_experiences(client, candidate, monkeypatch):
    h, job = candidate
    responses = iter([
        {"headline": "Ingénieur Full Stack", "summary": "Résumé adapté.",
         "skills": ["Kubernetes", "React", "reactjs", "Rust"],  # Kubernetes et Rust absents du profil
         "experiences": [{"id": 9999, "bullets": ["Expérience inventée"]}]},
        {"subject": "Candidature Full Stack", "letter": "Madame, Monsieur, " + "texte de lettre. " * 20},
        {"answers": [{"question": "q", "answer": "Réponse IA"}]},
    ])
    monkeypatch.setattr(llm, "llm_configured", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: json.dumps(next(responses)))
    app = client.post("/api/applications", headers=h, json={"job_id": job["id"]}).json()
    cv = app["tailored_cv"]
    assert app["generated_by"] == "llm"
    assert cv["skills"] == ["React"]  # filtré : uniquement des compétences du profil, sans doublon
    assert [e["company"] for e in cv["experiences"]] == ["Acme"]  # l'expérience inventée est ignorée
    assert cv["headline"] == "Ingénieur Full Stack"
    assert app["email_subject"] == "Candidature Full Stack"


def test_llm_failure_falls_back_with_warning(client, candidate, monkeypatch):
    h, job = candidate
    monkeypatch.setattr(llm, "llm_configured", lambda: True)

    def boom(*a, **k):
        raise llm.LLMUnavailable("limite atteinte")
    monkeypatch.setattr(llm, "chat", boom)
    app = client.post("/api/applications", headers=h, json={"job_id": job["id"]}).json()
    assert app["generated_by"] == "rules" and "limite atteinte" in app["warning"]
    assert app["cover_letter"]


def test_other_user_cannot_access_application(client, candidate):
    h, job = candidate
    app = client.post("/api/applications", headers=h, json={"job_id": job["id"]}).json()
    other = client.post("/api/auth/register", json={"email": "autre@test.ma", "password": "motdepasse123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/api/applications/{app['id']}", headers=h2).status_code == 404
    assert client.get(f"/api/applications/{app['id']}/cv.pdf", headers=h2).status_code == 404


def test_interview_full_flow_rules(client, candidate):
    h, job = candidate
    r = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 4, "interviewer": "tech"})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["role"] == job["title"] and len(s["questions"]) == 4 and s["interviewer"] == "tech"
    assert s["questions"][0]["type"] == "technical" and "React" in s["questions"][0]["question"]
    assert "avez-vous" in s["questions"][0]["question"]  # formulé pour l'oral, au vouvoiement

    q1, q2 = s["questions"][0], s["questions"][1]
    good = ("Sur mon projet chez Acme, la plateforme React devait gérer 2000 utilisateurs. J'ai refondu les "
            "composants, mis en place des tests et la difficulté principale était la performance : j'ai ajouté "
            "du cache. Résultat : temps de chargement divisé par deux. " * 2)
    s = client.post(f"/api/interviews/{s['id']}/questions/{q1['id']}/answer", headers=h, json={"answer": good}).json()
    s = client.post(f"/api/interviews/{s['id']}/questions/{q2['id']}/answer", headers=h, json={"answer": "Oui."}).json()
    scores = {q["id"]: q["score"] for q in s["questions"]}
    assert scores[q1["id"]] >= 6 and scores[q2["id"]] <= 2

    done = client.post(f"/api/interviews/{s['id']}/finish", headers=h).json()
    assert done["status"] == "completed" and 0 < done["overall_score"] < 100
    listing = client.get("/api/interviews", headers=h).json()
    assert listing[0]["answered"] == 2 and listing[0]["total"] == 4


def test_interview_free_role_and_validation(client, auth):
    assert client.post("/api/interviews", headers=auth, json={}).status_code == 422
    s = client.post("/api/interviews", headers=auth, json={"role": "Data Analyst", "count": 3}).json()
    assert s["job_id"] is None and len(s["questions"]) == 3
    assert client.post(f"/api/interviews/{s['id']}/finish", headers=auth).status_code == 400


def test_interview_llm_evaluation(client, candidate, monkeypatch):
    h, job = candidate
    responses = iter([
        {"questions": [{"type": "technical", "question": "Explique le rendu côté serveur avec React.",
                        "expected_points": ["SSR", "hydratation"]},
                       {"type": "motivation", "question": "Pourquoi TechCorp ?", "expected_points": []},
                       {"type": "weird", "question": "Question 3 ?"}]},
        {"score": "8", "feedback": "Bonne réponse.", "strengths": ["clair"], "improvements": ["chiffrer"],
         "improved_answer": "Meilleure réponse.", "reaction": "Intéressant, merci.",
         "follow_up": "Et comment gérez-vous le cache ?"},
        {"verdict": "Bon entretien.", "strengths": ["technique"], "improvements": ["exemples"],
         "next_steps": ["réviser SSR"]},
    ])
    monkeypatch.setattr(llm, "llm_configured", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: json.dumps(next(responses)))
    s = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 3}).json()
    assert s["generated_by"] == "llm" and s["questions"][2]["type"] == "behavioral"
    q = s["questions"][0]
    s = client.post(f"/api/interviews/{s['id']}/questions/{q['id']}/answer", headers=h,
                    json={"answer": "Le SSR rend la page côté serveur puis l'hydratation...", "allow_follow_up": True}).json()
    assert s["questions"][0]["score"] == 8 and s["questions"][0]["improved_answer"] == "Meilleure réponse."
    assert s["questions"][0]["reaction"] == "Intéressant, merci."
    assert s["questions"][1]["question"] == "Et comment gérez-vous le cache ?" and s["questions"][1]["follow_up"]
    done = client.post(f"/api/interviews/{s['id']}/finish", headers=h).json()
    assert done["overall_score"] == 80 and done["summary"]["next_steps"] == ["réviser SSR"]


def test_interviewer_type_changes_question_mix(client, candidate):
    h, job = candidate
    hr = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 5, "interviewer": "hr"}).json()
    types = [q["type"] for q in hr["questions"]]
    assert types[0] == "motivation" and types.count("technical") <= 1
    tech = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 5, "interviewer": "tech"}).json()
    assert [q["type"] for q in tech["questions"]].count("technical") >= 3


def test_voice_mode_follow_ups(client, candidate):
    h, job = candidate
    s = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 4, "interviewer": "hr"}).json()
    vague = {"answer": "Je pense que je suis motivé par le poste.", "allow_follow_up": True}

    def answer(sess, qid, body):
        return client.post(f"/api/interviews/{sess['id']}/questions/{qid}/answer", headers=h, json=body).json()

    q0 = s["questions"][0]
    s = answer(s, q0["id"], vague)
    assert len(s["questions"]) == 5 and s["questions"][1]["follow_up"] is True
    assert s["questions"][0]["reaction"]  # le recruteur réagit à voix haute
    assert "exemple concret" in s["questions"][1]["question"]
    # réévaluer la même réponse n'ajoute pas une deuxième relance
    s = answer(s, q0["id"], vague)
    assert len(s["questions"]) == 5
    # on ne relance pas une relance
    s = answer(s, s["questions"][1]["id"], vague)
    assert len(s["questions"]) == 5
    # deuxième relance possible, puis plafond atteint
    s = answer(s, s["questions"][2]["id"], vague)
    assert len(s["questions"]) == 6
    s = answer(s, s["questions"][4]["id"], vague)
    assert len(s["questions"]) == 6 and sum(q["follow_up"] for q in s["questions"]) == 2
    # mode écrit : jamais de relance
    w = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 3}).json()
    w = answer(w, w["questions"][0]["id"], {"answer": vague["answer"]})
    assert len(w["questions"]) == 3


def test_intent_detection_rules():
    from app.modules.interviews.service import detect_intent_rules as d
    assert d("mais bien sûr mais je comprends pas bien la passion") == "clarify"  # transcription réelle
    assert d("je comprends pas bien la question") == "clarify"
    assert d("Pouvez-vous répéter s'il vous plaît ?") == "repeat"
    assert d("Laissez-moi réfléchir un instant") == "wait"
    assert d("Honnêtement je ne sais pas") == "dont_know"
    assert d("Est-ce que vous faites du télétravail ?") == "candidate_question"
    assert d("euh") == "unclear"
    long_answer = ("Je ne sais pas si c'est la meilleure approche mais dans mon projet j'ai utilisé Airflow avec un DAG "
                   "qui extrait les données de PostgreSQL, les transforme avec Pandas et les charge dans l'entrepôt.")
    assert d(long_answer) == "answer"  # une vraie réponse, même si elle contient « je ne sais pas »


def test_voice_conversation_clarify_hint_and_move_on(client, candidate):
    h, job = candidate
    s = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 3, "interviewer": "tech"}).json()
    q = s["questions"][0]

    def say(text, qid=None):
        return client.post(f"/api/interviews/{s['id']}/questions/{qid or q['id']}/turn", headers=h,
                           json={"utterance": text})

    r = say("mais bien sûr mais je comprends pas bien la passion").json()
    assert r["intent"] == "clarify" and r["final"] is False and r["say"].startswith("Je reformule")
    assert r["session"]["questions"][0]["score"] is None  # pas noté : on attend sa réponse
    r = say("je ne sais pas").json()
    assert r["intent"] == "dont_know" and r["final"] is False and "piste" in r["say"]
    r = say("non vraiment je ne sais pas").json()
    assert r["final"] is True and "passons à la suite" in r["say"]
    done = r["session"]["questions"][0]
    assert done["score"] <= 2 and len(done["turns"]) == 6 and done["answer"].startswith("je ne sais pas")
    assert say("encore").status_code == 409  # question déjà traitée

    q2 = r["session"]["questions"][1]
    r = say("Est-ce que vous faites du télétravail ?", q2["id"]).json()
    assert r["intent"] == "candidate_question" and r["final"] is False and q2["question"] in r["say"]
    good = ("Dans mon stage chez Acme, j'ai utilisé React pour une plateforme de 300 utilisateurs ; la difficulté "
            "était la performance, j'ai ajouté du cache et la page charge deux fois plus vite.")
    r = say(good, q2["id"]).json()
    assert r["intent"] == "answer" and r["final"] is True and r["say"]
    assert r["session"]["questions"][1]["answer"] == good  # la question du candidat n'est pas comptée comme réponse


def test_voice_conversation_does_not_loop_forever(client, candidate):
    h, job = candidate
    s = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 3}).json()
    qid = s["questions"][0]["id"]
    for _ in range(5):
        r = client.post(f"/api/interviews/{s['id']}/questions/{qid}/turn", headers=h,
                        json={"utterance": "je ne comprends pas"}).json()
    assert r["final"] is True and "question suivante" in r["say"]


def test_voice_conversation_llm(client, candidate, monkeypatch):
    h, job = candidate
    s = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 3}).json()
    qid = s["questions"][0]["id"]
    replies = iter([
        {"intent": "clarify", "say": "Je reformule : comment organiseriez-vous les étapes de ce flux ?", "final": True},
        {"intent": "answer", "say": "D'accord, vous passeriez donc par une extraction quotidienne.", "final": True,
         "score": 6, "feedback": "Bonne base.", "strengths": ["structure"], "improvements": ["gestion des erreurs"],
         "improved_answer": "…", "follow_up": "Et si l'extraction échoue, que se passe-t-il ?"},
    ])
    monkeypatch.setattr(llm, "llm_configured", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: json.dumps(next(replies)))
    r = client.post(f"/api/interviews/{s['id']}/questions/{qid}/turn", headers=h,
                    json={"utterance": "je comprends pas bien la passion"}).json()
    assert r["intent"] == "clarify" and r["final"] is False  # « final » d'une reformulation ignoré
    r = client.post(f"/api/interviews/{s['id']}/questions/{qid}/turn", headers=h,
                    json={"utterance": "j'extrairais les données chaque jour puis je les chargerais"}).json()
    qs = r["session"]["questions"]
    assert r["final"] and qs[0]["score"] == 6 and qs[0]["reaction"].startswith("D'accord")
    assert qs[1]["follow_up"] and qs[1]["question"] == "Et si l'extraction échoue, que se passe-t-il ?"


def test_closing_questions(client, candidate):
    h, job = candidate
    s = client.post("/api/interviews", headers=h, json={"job_id": job["id"], "count": 3}).json()
    assert client.post(f"/api/interviews/{s['id']}/closing", headers=h, json={"utterance": "non merci"}).json()["done"]
    r = client.post(f"/api/interviews/{s['id']}/closing", headers=h,
                    json={"utterance": "Comment est organisée l'équipe technique ?"}).json()
    assert r["done"] is False and r["say"]
    r = client.post(f"/api/interviews/{s['id']}/closing", headers=h,
                    json={"utterance": "Je voulais juste dire que j'ai apprécié l'échange"}).json()
    assert r["done"] is True  # une simple remarque n'appelle pas de réponse
