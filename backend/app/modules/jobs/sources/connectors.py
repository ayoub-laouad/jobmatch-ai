"""Connecteurs vers des sources d'offres LÉGALES (API publiques documentées).

- Arbeitnow : API publique gratuite, sans clé (Europe, beaucoup d'offres en Allemagne + remote).
- Remotive  : API publique gratuite, sans clé (offres en télétravail ; citer Remotive comme source).
- Adzuna    : API gratuite avec clé (developer.adzuna.com), couvre notamment la France.

Pour ajouter une source (ex. un site marocain), créer une classe avec `fetch()` et l'ajouter à SOURCES,
après avoir vérifié ses conditions d'utilisation et son robots.txt (CDCF 4.2).
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.modules.jobs.sources.base import USER_AGENT, RawJob
from app.modules.matching.skills import normalize

log = logging.getLogger(__name__)
_TIMEOUT = httpx.Timeout(20.0)
_PAUSE_BETWEEN_PAGES = 1.0  # limite de débit : on ne surcharge pas les serveurs sources


def _get(url: str, params: dict | None = None) -> dict:
    r = httpx.get(url, params=params, headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                  timeout=_TIMEOUT, follow_redirects=True)
    r.raise_for_status()
    return r.json()


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _matches(query: str, *fields: str) -> bool:
    if not query:
        return True
    hay = normalize(" ".join(fields))
    return all(w in hay for w in normalize(query).split())


class ArbeitnowSource:
    name, label, requires_key = "arbeitnow", "Arbeitnow (Europe)", False
    URL = "https://www.arbeitnow.com/api/job-board-api"

    def available(self) -> bool:
        return True

    def fetch(self, query: str = "", limit: int = 50) -> list[RawJob]:
        out: list[RawJob] = []
        for page in range(1, 6):  # l'API ne filtre pas : on parcourt quelques pages et on filtre ici
            data = _get(self.URL, {"page": page}).get("data") or []
            for j in data:
                if not _matches(query, j.get("title", ""), " ".join(j.get("tags") or []), j.get("description", "")[:2000]):
                    continue
                ts = j.get("created_at")
                out.append(RawJob(
                    source=self.name, external_id=str(j.get("slug", "")), url=j.get("url", ""),
                    title=j.get("title", ""), company=j.get("company_name", ""), location=j.get("location", ""),
                    description_html=j.get("description", ""), remote=bool(j.get("remote")),
                    published_at=datetime.fromtimestamp(ts, tz=timezone.utc) if isinstance(ts, (int, float)) else None,
                    contract_type=", ".join(j.get("job_types") or [])[:50], tags=j.get("tags") or [],
                ))
                if len(out) >= limit:
                    return out
            if not data:
                break
            time.sleep(_PAUSE_BETWEEN_PAGES)
        return out


class RemotiveSource:
    name, label, requires_key = "remotive", "Remotive (télétravail)", False
    URL = "https://remotive.com/api/remote-jobs"

    def available(self) -> bool:
        return True

    def fetch(self, query: str = "", limit: int = 50) -> list[RawJob]:
        params = {"limit": limit}
        if query:
            params["search"] = query
        jobs = _get(self.URL, params).get("jobs") or []
        return [RawJob(
            source=self.name, external_id=str(j.get("id", "")), url=j.get("url", ""), title=j.get("title", ""),
            company=j.get("company_name", ""), location=j.get("candidate_required_location", "") or "Remote",
            description_html=j.get("description", ""), remote=True,
            published_at=_parse_iso(j.get("publication_date")),
            contract_type=(j.get("job_type") or "").replace("_", " "), salary=j.get("salary") or "",
            tags=j.get("tags") or [],
        ) for j in jobs[:limit]]


class AdzunaSource:
    name, label, requires_key = "adzuna", "Adzuna (France et autres pays)", True
    URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"

    def available(self) -> bool:
        s = get_settings()
        return bool(s.adzuna_app_id and s.adzuna_app_key)

    def fetch(self, query: str = "", limit: int = 50) -> list[RawJob]:
        s = get_settings()
        out: list[RawJob] = []
        page = 1
        while len(out) < limit and page <= 5:
            params = {"app_id": s.adzuna_app_id, "app_key": s.adzuna_app_key,
                      "results_per_page": min(50, limit - len(out)), "content-type": "application/json"}
            if query:
                params["what"] = query
            results = _get(self.URL.format(country=s.adzuna_country, page=page), params).get("results") or []
            for j in results:
                smin, smax = j.get("salary_min"), j.get("salary_max")
                out.append(RawJob(
                    source=self.name, external_id=str(j.get("id", "")), url=j.get("redirect_url", ""),
                    title=j.get("title", ""), company=(j.get("company") or {}).get("display_name", ""),
                    location=(j.get("location") or {}).get("display_name", ""),
                    description_html=j.get("description", ""), published_at=_parse_iso(j.get("created")),
                    contract_type={"permanent": "CDI", "contract": "CDD"}.get(j.get("contract_type") or "", ""),
                    salary=f"{smin:,.0f} - {smax:,.0f}" if smin and smax else "",
                ))
            if not results:
                break
            page += 1
            time.sleep(_PAUSE_BETWEEN_PAGES)
        return out


SOURCES = {s.name: s for s in [ArbeitnowSource(), RemotiveSource(), AdzunaSource()]}
