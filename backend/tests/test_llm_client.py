import httpx
import pytest

from app.core.config import get_settings
from app.modules.ai import llm


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


MODELS = {"data": [{"id": "whisper-large-v3"}, {"id": "llama-3.1-8b-instant"}, {"id": "openai/gpt-oss-120b"},
                   {"id": "meta-llama/llama-prompt-guard-2-22m"}, {"id": "openai/gpt-oss-20b"}]}


@pytest.fixture
def groq(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_provider", "groq")
    monkeypatch.setattr(s, "llm_api_key", "gsk_test")
    monkeypatch.setattr(s, "llm_model", None)
    monkeypatch.setattr(llm, "_auto_model", None)
    monkeypatch.setattr(llm, "_rejected_models", set())
    monkeypatch.setattr(httpx, "get", lambda url, headers, timeout: _Resp(200, MODELS))
    return s


def test_groq_request_format(groq, monkeypatch):
    seen = {}

    def fake_post(url, json, headers, timeout):
        seen.update(url=url, json=json, headers=headers)
        return _Resp(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    assert llm.chat_json("system", "user") == {"ok": True}
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["json"]["model"] == "openai/gpt-oss-120b"  # meilleur modèle de la liste, choisi automatiquement
    assert seen["json"]["reasoning_effort"] == "low"
    assert seen["json"]["response_format"] == {"type": "json_object"}
    assert seen["headers"]["Authorization"] == "Bearer gsk_test"


def test_rate_limit_is_explained(groq, monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(429, {}))
    with pytest.raises(llm.LLMUnavailable, match="limite gratuite"):
        llm.chat([{"role": "user", "content": "x"}])


def test_ollama_needs_no_key(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_provider", "ollama")
    monkeypatch.setattr(s, "llm_api_key", None)
    assert llm.llm_configured()
    assert s.resolved_llm[0] == "http://localhost:11434/v1"


def test_cv_falls_back_with_visible_reason(groq, monkeypatch):
    from app.modules.cv.extractor import extract_profile
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(401, {}))
    draft = extract_profile("Ayoub LAOUAD\nayoub@example.com\nCompétences : Python, SQL, Docker. " * 2)
    assert draft.method == "rules"
    assert "clé API refusée" in draft.warnings[0]
    assert llm.status()["last_error"].startswith("clé API refusée")


def test_switches_model_when_retired(groq, monkeypatch):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append(json["model"])
        if json["model"] == "openai/gpt-oss-120b":
            return _Resp(404, {"error": {"code": "model_not_found"}})
        return _Resp(200, {"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    assert llm.chat([{"role": "user", "content": "x"}]) == "ok"
    assert calls == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert llm.status()["model"] == "openai/gpt-oss-20b"


def test_explicit_model_not_found_is_explained(groq, monkeypatch):
    monkeypatch.setattr(groq, "llm_model", "llama-3.3-70b-versatile")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(404, {"error": {"code": "model_not_found"}}))
    with pytest.raises(llm.LLMUnavailable, match="Supprime la ligne LLM_MODEL"):
        llm.chat([{"role": "user", "content": "x"}])


def test_pick_model_skips_non_chat_models():
    assert llm.pick_model(["whisper-large-v3", "llama-3.1-8b-instant"]) == "llama-3.1-8b-instant"
    assert llm.pick_model(["whisper-large-v3"]) is None


def test_user_agent_is_valid_http_header():
    from app.modules.jobs.sources.base import USER_AGENT
    req = httpx.Request("GET", "https://example.com", headers={"User-Agent": USER_AGENT})  # lèverait sinon
    assert req.headers["User-Agent"] == USER_AGENT
