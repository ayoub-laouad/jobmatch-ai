import os
import tempfile
from pathlib import Path

import pytest

# Environnement de test isolé : base temporaire, pas d'IA externe, pas de téléchargement de modèle
_tmp = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.as_posix()}"
os.environ["LLM_PROVIDER"] = "none"
os.environ["EMBEDDINGS_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-with-enough-length-1234"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


_counter = {"n": 0}


@pytest.fixture
def auth(client):
    """Crée un nouvel utilisateur et renvoie ses en-têtes d'authentification."""
    _counter["n"] += 1
    r = client.post("/api/auth/register", json={"email": f"user{_counter['n']}@test.ma",
                                                "password": "motdepasse123", "full_name": "Ayoub Test"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


JOB_TEXT = """Développeur Full Stack React / Node.js (H/F) - CDI - Casablanca
Nous recherchons un développeur Full Stack pour renforcer notre équipe produit.
Missions : développer des fonctionnalités en React et TypeScript, concevoir des API REST avec Node.js,
modéliser les données dans PostgreSQL.
Profil : Bac+5 en informatique, minimum 2 ans d'expérience. Maîtrise de Git.
La connaissance de Docker et Kubernetes serait un plus.
Esprit d'équipe et autonomie. Télétravail hybride possible."""
