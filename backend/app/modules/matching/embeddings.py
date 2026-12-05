"""Similarité sémantique locale et gratuite.

1) fastembed + modèle multilingue (FR/EN/AR) exécuté sur le CPU, téléchargé une seule fois (~220 Mo) ;
2) sinon, repli automatique sur une similarité lexicale (cosinus sur mots), sans dépendance.
"""
from __future__ import annotations

import logging
import math
import re
import threading
from collections import Counter

from app.core.config import get_settings
from app.modules.matching.skills import normalize

log = logging.getLogger(__name__)

_model = None
_failed_reason: str | None = None
_lock = threading.Lock()


def _get_model():
    """Renvoie le modèle s'il est prêt, sinon None (sans jamais bloquer une requête pendant le chargement)."""
    global _failed_reason
    s = get_settings()
    if not s.embeddings_enabled:
        _failed_reason = "désactivé (EMBEDDINGS_ENABLED=false)"
        return None
    return _model


def warm_up() -> None:
    """Charge le modèle (téléchargement unique ~220 Mo au premier lancement). Appelé dans un thread au démarrage."""
    global _model, _failed_reason
    s = get_settings()
    if not s.embeddings_enabled or _model is not None or not _lock.acquire(blocking=False):
        return
    try:
        from fastembed import TextEmbedding
        log.info("Chargement du modèle d'embeddings %s...", s.embeddings_model)
        _model = TextEmbedding(model_name=s.embeddings_model)
        _failed_reason = None
        log.info("Modèle d'embeddings prêt : matching sémantique actif")
    except Exception as e:  # paquet absent, pas de réseau au 1er lancement, etc.
        _failed_reason = f"{type(e).__name__}: {e}"[:300]
        log.warning("Embeddings indisponibles, repli lexical : %s", _failed_reason)
    finally:
        _lock.release()


def model_name() -> str | None:
    return get_settings().embeddings_model if _get_model() is not None else None


def embed(texts: list[str]) -> list[list[float]] | None:
    model = _get_model()
    if model is None:
        return None
    return [vec.tolist() for vec in model.embed([t[:4000] for t in texts])]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


_STOP = set("""a au aux avec ce ces dans de des du elle en et eux il je la le les leur lui ma mais me meme mes moi
mon ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous
c d j l m n s t y ete etre avoir est sont the and or of to in for with on at by an be is are as from this that will
you your we our it its their has have can not all any job poste offre profil mission missions vous nous h f m""".split())


def lexical_similarity(a: str, b: str) -> float:
    def bag(t: str) -> Counter:
        return Counter(w for w in re.findall(r"[a-z0-9+#.]{2,}", normalize(t)) if w not in _STOP)
    ba, bb = bag(a), bag(b)
    common = set(ba) & set(bb)
    dot = sum(ba[w] * bb[w] for w in common)
    na = math.sqrt(sum(v * v for v in ba.values()))
    nb = math.sqrt(sum(v * v for v in bb.values()))
    return dot / (na * nb) if na and nb else 0.0


def status() -> dict:
    s = get_settings()
    loaded = _model is not None
    return {
        "mode": "semantic" if loaded else ("lexical" if _failed_reason else ("loading" if _lock.locked() else "lexical")),
        "model": s.embeddings_model if s.embeddings_enabled else None,
        "fallback_reason": _failed_reason,
    }
