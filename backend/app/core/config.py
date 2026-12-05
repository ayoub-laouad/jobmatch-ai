"""Configuration centralisée, lue depuis les variables d'environnement / le fichier .env."""
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # dossier backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "JobMatch AI"
    environment: str = "development"

    # Base de données : SQLite en local, PostgreSQL en production
    # ex. postgresql+psycopg://user:pass@localhost:5432/jobmatch
    database_url: str = f"sqlite:///{(BASE_DIR / 'jobmatch.db').as_posix()}"

    # Sécurité (JWT)
    secret_key: str = ""  # vide : une clé aléatoire est générée et conservée dans backend/.secret_key
    access_token_expire_minutes: int = 60 * 24 * 7
    jwt_algorithm: str = "HS256"

    # Front-end autorisé (CORS)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # IA générative (API compatible OpenAI) : "groq", "ollama", "openai_compatible" ou "none"
    llm_provider: str = "groq"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_timeout_seconds: float = 90.0

    # Embeddings sémantiques locaux (fastembed). Si indisponible -> repli lexical.
    embeddings_enabled: bool = True
    embeddings_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # Sources d'offres
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_country: str = "fr"

    # Upload de CV
    max_cv_size_mb: int = 10

    # Envoi des candidatures par e-mail (Gmail : mot de passe d'application, pas ton mot de passe habituel)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None

    @property
    def resolved_llm(self) -> tuple[str | None, str | None, str | None]:
        """Retourne (base_url, api_key, model) selon le fournisseur choisi."""
        p = self.llm_provider.lower()
        if p == "groq":
            return (
                self.llm_base_url or "https://api.groq.com/openai/v1",
                self.llm_api_key,
                self.llm_model,  # vide : choix automatique parmi les modèles disponibles
            )
        if p == "ollama":
            return (
                self.llm_base_url or "http://localhost:11434/v1",
                self.llm_api_key or "ollama",
                self.llm_model or "qwen2.5:7b",
            )
        if p == "openai_compatible":
            return self.llm_base_url, self.llm_api_key, self.llm_model
        return None, None, None


def _persistent_secret() -> str:
    """Clé JWT générée une fois et conservée localement, pour ne jamais tourner avec une clé par défaut."""
    path = BASE_DIR / ".secret_key"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    path.write_text(key, encoding="utf-8")
    return key


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.secret_key or s.secret_key == "change-me":
        s.secret_key = _persistent_secret()
    return s
