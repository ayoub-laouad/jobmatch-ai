"""Client LLM unique pour tous les fournisseurs compatibles OpenAI (Groq, Ollama, OpenRouter, ...).

Toutes les fonctions IA de l'app passent par ici : changer de fournisseur = changer 3 lignes du .env.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    """Aucun LLM configuré ou le fournisseur ne répond pas."""


_last_error: str | None = None  # dernière erreur du fournisseur, affichée dans l'interface


def _fail(message: str) -> LLMUnavailable:
    global _last_error
    _last_error = message
    log.warning("IA : %s", message)
    return LLMUnavailable(message)


# --- Choix du modèle -------------------------------------------------------
# Les fournisseurs gratuits retirent souvent leurs modèles. Si LLM_MODEL n'est pas fixé, on demande
# au fournisseur la liste des modèles accessibles avec la clé et on prend le meilleur de cette liste.
_PREFERRED = ["openai/gpt-oss-120b", "llama-3.3-70b", "qwen/qwen3", "moonshotai/kimi", "meta-llama/llama-4-maverick",
              "openai/gpt-oss-20b", "meta-llama/llama-4-scout", "llama-3.1-8b"]
_NOT_CHAT = ("whisper", "orpheus", "guard", "safeguard", "tts", "compound", "playai", "distil")
_auto_model: str | None = None
_rejected_models: set[str] = set()


def _headers(api_key: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


def pick_model(ids: list[str]) -> str | None:
    candidates = [i for i in ids if i not in _rejected_models and not any(x in i.lower() for x in _NOT_CHAT)]
    for pref in _PREFERRED:
        for model_id in candidates:
            if model_id.startswith(pref):
                return model_id
    return candidates[0] if candidates else None


def _discover_model(base_url: str, api_key: str | None) -> str:
    try:
        r = httpx.get(f"{base_url.rstrip('/')}/models", headers=_headers(api_key), timeout=20)
    except httpx.HTTPError as e:
        raise _fail(f"fournisseur IA injoignable ({type(e).__name__}: {e})") from e
    if r.status_code == 401:
        raise _fail("clé API refusée (401) : vérifie LLM_API_KEY dans backend/.env")
    if r.status_code >= 400:
        raise _fail(f"impossible de lister les modèles ({r.status_code}) : {r.text[:200]}")
    ids = [m["id"] for m in r.json().get("data", []) if m.get("active", True)]
    model = pick_model(ids)
    if not model:
        raise _fail(f"aucun modèle de conversation disponible pour cette clé (modèles vus : {', '.join(ids[:10])})")
    log.info("IA : modèle choisi automatiquement : %s", model)
    return model


def _model_is_auto() -> bool:
    s = get_settings()
    return not s.llm_model and s.llm_provider.lower() in ("groq", "openai_compatible")


def current_model() -> str | None:
    """Modèle effectivement utilisé (fixé dans .env, ou choisi automatiquement)."""
    global _auto_model
    s = get_settings()
    base_url, api_key, model = s.resolved_llm
    if model:
        return model
    if _model_is_auto() and base_url:
        if _auto_model is None:
            _auto_model = _discover_model(base_url, api_key)
        return _auto_model
    return None


def llm_configured() -> bool:
    s = get_settings()
    base_url, api_key, model = s.resolved_llm
    if not base_url or not (model or _model_is_auto()):
        return False
    return s.llm_provider.lower() == "ollama" or bool(api_key)


def chat(messages: list[dict[str, str]], *, json_mode: bool = False, temperature: float = 0.2,
         max_tokens: int = 2048) -> str:
    global _auto_model, _last_error
    s = get_settings()
    base_url, api_key, _ = s.resolved_llm
    if not llm_configured():
        raise LLMUnavailable("Aucun modèle IA configuré (voir LLM_PROVIDER / LLM_API_KEY dans backend/.env)")

    for attempt in range(3):
        model = current_model()
        payload: dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature,
                                   "max_tokens": max_tokens}
        if "gpt-oss" in (model or ""):
            payload["reasoning_effort"] = "low"  # modèles « raisonnants » : réponse plus rapide
            payload["max_tokens"] = max_tokens + 1500  # le raisonnement consomme aussi des tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = httpx.post(f"{base_url.rstrip('/')}/chat/completions", json=payload, headers=_headers(api_key),
                           timeout=s.llm_timeout_seconds)
        except httpx.HTTPError as e:
            raise _fail(f"fournisseur IA injoignable ({type(e).__name__}: {e})") from e

        body = r.text[:400]
        if r.status_code in (400, 404) and ("model_not_found" in body or "decommissioned" in body
                                            or "does not exist" in body) and _model_is_auto() and attempt < 2:
            log.warning("IA : modèle %s indisponible, choix d'un autre modèle", model)
            _rejected_models.add(model or "")
            _auto_model = None
            continue
        if r.status_code == 400 and json_mode and ("json" in body.lower() or "response_format" in body) and attempt < 2:
            json_mode = False  # certains modèles refusent le mode JSON strict : on parse le texte nous-mêmes
            continue
        if r.status_code == 401:
            raise _fail("clé API refusée (401) : vérifie LLM_API_KEY dans backend/.env")
        if r.status_code == 429:
            raise _fail("limite gratuite du fournisseur atteinte (429), réessaie dans une minute")
        if r.status_code in (400, 404) and ("model_not_found" in body or "does not exist" in body):
            raise _fail(f"le modèle « {model} » n'est pas disponible pour ta clé. Supprime la ligne LLM_MODEL "
                        "de backend/.env pour un choix automatique")
        if r.status_code >= 400:
            raise _fail(f"erreur du fournisseur IA ({r.status_code}) : {body}")
        _last_error = None
        return r.json()["choices"][0]["message"].get("content") or ""
    raise _fail("aucun modèle n'a pu répondre")


def extract_json(text: str) -> dict:
    """Récupère l'objet JSON d'une réponse, même entourée de texte ou de ```json```."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise


def chat_json(system: str, user: str, *, max_tokens: int = 3000) -> dict:
    """Appel LLM qui doit renvoyer un objet JSON ; une seconde tentative si la sortie est invalide."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last_error: Exception | None = None
    for _ in range(2):
        out = chat(messages, json_mode=True, max_tokens=max_tokens)
        try:
            return extract_json(out)
        except (json.JSONDecodeError, ValueError) as e:
            last_error = e
            messages += [{"role": "assistant", "content": out},
                         {"role": "user", "content": "Réponse invalide. Renvoie uniquement l'objet JSON demandé."}]
    raise _fail(f"le modèle n'a pas renvoyé de JSON valide ({last_error})")


def status() -> dict:
    s = get_settings()
    _, _, model = s.resolved_llm
    return {"provider": s.llm_provider, "model": model or _auto_model or ("auto" if _model_is_auto() else None),
            "configured": llm_configured(), "last_error": _last_error}
