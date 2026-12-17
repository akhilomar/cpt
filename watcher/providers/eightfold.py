"""Eightfold careers sites (careers_url: https://careers.<company domain>, e.g. careers.micron.com)."""
from urllib.parse import urlsplit

from ..models import FetchError, Job
from ._util import origin, parse_date

PAGE = 10  # fixed by the API; num/limit/pageSize are ignored (checked 2026-12-14)
MAX_PAGES = 100


def fetch(company, http, roles) -> list[Job]:
    base = origin(company.careers_url)
    params = {"domain": urlsplit(base).netloc.removeprefix("careers."), "query": "",
              "location": roles.search_country or ""}  # verified 2026-12-14: Micron, India gives 336 jobs
    jobs: dict[str, Job] = {}
    for page in range(MAX_PAGES):
        data = (http.get_json(base + "/api/pcsx/search", params={**params, "start": page * PAGE}) or {}).get("data") or {}
        total, rows = int(data.get("count") or 0), data.get("positions") or []
        for r in rows:
            location = "; ".join(r.get("locations") or [])
            jobs[f"eightfold:{r['id']}"] = Job(
                id=f"eightfold:{r['id']}", company=company.name, title=str(r["name"]).strip(), location=location,
                url=base + r["positionUrl"], posted_at=parse_date(r.get("postedTs")), location_known=bool(location))
        if not rows or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")
