"""Référentiel de compétences : normalisation, synonymes, détection dans un texte, compétences implicites."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "skills.json"

# Noms trop ambigus pour être détectés tels quels dans un texte (on passe par leurs alias).
_NAME_DETECTION_DISABLED = {"c", "r", "go"}
# Mots courants qui ne comptent comme compétence que s'ils sont écrits avec la casse canonique.
_CASE_SENSITIVE = {"Excel", "Swift", "Rust", "Ruby", "Spring", "Dart", "Flask", "Sketch", "Tableau", "Lean",
                   "Looker", "Audit", "Finance", "Helm"}


def normalize(text: str) -> str:
    """minuscules, sans accents, espaces compactés. Garde + # . / pour C++, C#, .NET, CI/CD."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"[^a-z0-9+#./ \-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class SkillEntry:
    name: str
    category: str
    aliases: list[str] = field(default_factory=list)
    implies: list[str] = field(default_factory=list)


class Taxonomy:
    def __init__(self, entries: list[SkillEntry]):
        self.entries = {e.name: e for e in entries}
        self._lookup: dict[str, str] = {}
        for e in entries:
            for term in [e.name, *e.aliases]:
                self._lookup.setdefault(normalize(term), e.name)
        self._patterns = self._build_patterns(entries)

    @staticmethod
    def _build_patterns(entries: list[SkillEntry]) -> list[tuple[re.Pattern, str, bool]]:
        """(motif, nom canonique, sensible_à_la_casse) pour chaque terme détectable."""
        patterns: list[tuple[re.Pattern, str, bool]] = []
        for e in entries:
            terms = list(e.aliases)
            if normalize(e.name) not in _NAME_DETECTION_DISABLED:
                terms.append(e.name)
            for term in sorted(set(terms), key=len, reverse=True):
                short_alpha = len(term) <= 3 and term.replace(" ", "").isalpha()
                case_sensitive = short_alpha or term in _CASE_SENSITIVE
                body = re.escape(term if case_sensitive else normalize(term)).replace(r"\ ", r"[\s\-]+")
                if short_alpha:  # ex. "JS", "UX", "IoT" : casse canonique ou MAJUSCULES
                    body = rf"(?:{body}|{re.escape(term.upper())})"
                pat = re.compile(rf"(?<![A-Za-z0-9+#]){body}(?![A-Za-z0-9+#])")
                patterns.append((pat, e.name, case_sensitive))
        return patterns

    # --- API publique -------------------------------------------------
    def canonical(self, name: str) -> str | None:
        """Nom canonique d'une compétence (ou None si hors référentiel)."""
        return self._lookup.get(normalize(name))

    def canonical_or_self(self, name: str) -> str:
        return self.canonical(name) or name.strip()

    def key(self, name: str) -> str:
        """Clé de comparaison : canonique normalisé (ou le texte normalisé si inconnu)."""
        return normalize(self.canonical_or_self(name))

    def category(self, name: str) -> str:
        c = self.canonical(name)
        return self.entries[c].category if c else "other"

    def detect(self, text: str) -> list[str]:
        """Compétences du référentiel citées dans un texte libre, dans l'ordre d'apparition."""
        if not text:
            return []
        norm = normalize(text)
        found: dict[str, int] = {}
        for pat, name, case_sensitive in self._patterns:
            target = text if case_sensitive else norm
            m = pat.search(target)
            if m and (name not in found or m.start() < found[name]):
                found[name] = m.start()
        return sorted(found, key=found.get)

    def implied(self, names: list[str]) -> set[str]:
        """Fermeture transitive des compétences impliquées (Django -> Python...)."""
        out: set[str] = set()
        stack = [self.canonical(n) for n in names]
        while stack:
            n = stack.pop()
            if not n or n not in self.entries:
                continue
            for imp in self.entries[n].implies:
                if imp not in out:
                    out.add(imp)
                    stack.append(imp)
        return out

    def search(self, q: str, limit: int = 10) -> list[dict]:
        nq = normalize(q)
        if not nq:
            return []
        scored = []
        for e in self.entries.values():
            terms = [normalize(e.name), *(normalize(a) for a in e.aliases)]
            if any(t.startswith(nq) for t in terms):
                scored.append((0 if normalize(e.name).startswith(nq) else 1, len(e.name), e))
            elif any(nq in t for t in terms):
                scored.append((2, len(e.name), e))
        scored.sort(key=lambda x: (x[0], x[1]))
        return [{"name": e.name, "category": e.category} for _, _, e in scored[:limit]]



@lru_cache
def get_taxonomy() -> Taxonomy:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return Taxonomy([SkillEntry(**d) for d in raw])
