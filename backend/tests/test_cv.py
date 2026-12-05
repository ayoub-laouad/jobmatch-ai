import io

from docx import Document

from app.modules.ai import llm
from app.modules.cv import extractor
from app.modules.cv.schemas import _clean_date


def _docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for ln in lines:
        doc.add_paragraph(ln)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


CV_LINES = ["Ayoub Laouad", "ayoub.laouad@example.com | +212 6 12 34 56 78", "Ingénieur Data",
            "Compétences : Python, Pandas, scikit-learn, SQL, Power BI, Docker",
            "Expérience : Stage Data Scientist chez OCP (2024)", "Langues : Français, Anglais, Arabe"]


def test_parse_docx_rules_mode(client, auth):
    files = {"file": ("cv.docx", _docx_bytes(CV_LINES),
                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    r = client.post("/api/cv/parse", headers=auth, files=files)
    assert r.status_code == 200, r.text
    draft = r.json()
    assert draft["method"] == "rules"
    assert draft["personal"]["email"] == "ayoub.laouad@example.com"
    assert draft["personal"]["first_name"] == "Ayoub"
    names = {s["name"] for s in draft["skills"]}
    assert {"Python", "Pandas", "scikit-learn", "SQL", "Power BI", "Docker", "Anglais"} <= names


def test_parse_rejects_bad_files(client, auth):
    r = client.post("/api/cv/parse", headers=auth, files={"file": ("cv.txt", b"hello", "text/plain")})
    assert r.status_code == 422
    r = client.post("/api/cv/parse", headers=auth, files={"file": ("cv.pdf", b"%PDF-broken", "application/pdf")})
    assert r.status_code == 422


def test_apply_draft_only_fills_empty_fields(client, auth):
    client.put("/api/profile", headers=auth, json={"first_name": "Déjà", "city": "Rabat"})
    client.post("/api/profile/skills", headers=auth, json={"name": "Python", "level": "expert"})
    payload = {
        "personal": {"first_name": "Ayoub", "phone": "+212612345678", "headline": "Ingénieur Data"},
        "skills": [{"name": "python", "level": "beginner"}, {"name": "Pandas", "level": "advanced"},
                   {"name": "pandas", "level": "advanced"}],
        "experiences": [{"title": "Data Scientist", "company": "OCP", "start_date": "2024-02", "end_date": "2024-08"}],
        "education": [{"school": "INSEA", "degree": "Master", "level": "bac+5", "start_date": "2024", "end_date": "2026"}],
        "languages": [{"name": "Anglais", "level": "C1"}],
    }
    out = client.post("/api/cv/apply", headers=auth, json=payload).json()
    assert out["profile"]["first_name"] == "Déjà"  # non écrasé
    assert out["profile"]["phone"] == "+212612345678"  # champ vide rempli
    skills = {s["name"]: s["level"] for s in out["skills"]}
    assert skills["Python"] == "expert" and skills["Pandas"] == "advanced"
    assert len(out["experiences"]) == 1 and len(out["education"]) == 1
    # ré-appliquer le même CV ne crée pas de doublons
    out2 = client.post("/api/cv/apply", headers=auth, json=payload).json()
    assert len(out2["experiences"]) == 1 and len(out2["skills"]) == len(out["skills"])


def test_llm_extraction_is_sanitized(monkeypatch):
    messy = """```json
    {"personal": {"first_name": "Ayoub", "last_name": null, "email": "a@b.ma"},
     "skills": [{"name": "reactjs", "level": "très bon", "category": "tech"}, {"name": ""}],
     "experiences": [{"title": "Dev", "company": "X", "start_date": "03/2022", "end_date": "2023", "current": "false"},
                     {"company": "sans titre"}],
     "education": [{"school": "ENSA", "level": "Bac + 5"}]}
    ```"""
    monkeypatch.setattr(llm, "llm_configured", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: messy)
    draft = extractor.extract_profile("Ayoub, développeur React depuis 2022. " * 3)
    assert draft.method == "llm"
    assert draft.personal.last_name == ""
    assert [s.name for s in draft.skills][0] == "React"
    assert draft.skills[0].level == "intermediate"
    assert len(draft.experiences) == 1 and draft.experiences[0].start_date == "2022-03"
    assert draft.education[0].level == "bac+5"


def test_clean_date():
    assert _clean_date("03/2021") == "2021-03"
    assert _clean_date("2021-3") == "2021-03"
    assert _clean_date("Sept 2020") == "2020"
    assert _clean_date("présent") == ""
