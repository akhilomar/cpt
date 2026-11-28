from dataclasses import dataclass, field
from datetime import date
from typing import Literal


@dataclass(frozen=True)
class Job:
    id: str  # "<provider>:<native id>"
    company: str
    title: str
    location: str
    url: str
    posted_at: date | None = None
    description: str | None = None
    location_known: bool = True
    native: dict = field(default_factory=dict, compare=False, hash=False)  # adapter-only, not saved


@dataclass
class Details:
    title: str | None = None
    description: str | None = None
    posted_at: date | None = None
    location: str | None = None


@dataclass
class Decision:
    result: Literal["accept", "near_miss", "reject"]
    rule: str
    score: int
    normalized: str


@dataclass
class Company:
    name: str
    provider: str | None = None
    careers_url: str | None = None
    front_end: str | None = None
    enabled: bool = True
    selectors: dict = field(default_factory=dict)


@dataclass
class RunSummary:
    companies_ok: int = 0
    companies_failed: int = 0
    new_jobs: int = 0
    accepted: int = 0
    near_misses: int = 0
    pushes_sent: int = 0
    pushes_failed: int = 0


class FetchError(Exception):
    """Expected fetch failure; the message goes to health.last_error."""
