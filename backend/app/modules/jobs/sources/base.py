from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class RawJob:
    """Offre telle que fournie par une source, avant normalisation et analyse."""
    source: str
    external_id: str
    url: str
    title: str
    company: str
    location: str
    description_html: str
    published_at: datetime | None = None
    remote: bool | None = None
    contract_type: str = ""
    salary: str = ""
    tags: list[str] | None = None


class JobSource(Protocol):
    name: str
    label: str
    requires_key: bool

    def available(self) -> bool: ...

    def fetch(self, query: str = "", limit: int = 50) -> list[RawJob]: ...


# Les en-têtes HTTP doivent être en ASCII pur (pas d'accents)
USER_AGENT = "JobMatchAI/0.1 (personal job aggregator; respects robots.txt and rate limits)"
