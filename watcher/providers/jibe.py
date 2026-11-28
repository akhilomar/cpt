from urllib.parse import urlsplit

from ..match import strip_html
from ..models import FetchError, Job
from ._util import join, parse_date

PAGE = 100
MAX_PAGES = 50


def api_url(url: str) -> tuple[str, str]:
    p = urlsplit(url or "")
    if p.scheme != "https" or not p.netloc:
        raise FetchError(f"jibe: expected https://<board>/jobs, got {url}")
    path = p.path.rstrip("/") or "/jobs"
    return f"https://{p.netloc}{path if path.startswith('/api/') else '/api' + path}", f"https://{p.netloc}"


def fetch(company, http, roles) -> list[Job]:
    api, origin = api_url(company.careers_url)
    jobs: dict[str, Job] = {}
    total = None
    params = {"limit": PAGE}
    if roles.search_country:  # verified 2026-11-28: PepsiCo country=India gives the same 210 jobs
        params["country"] = roles.search_country
    for page in range(1, MAX_PAGES + 1):
        data = http.get_json(api, params={**params, "page": page})
        if total is None:
            total = int(data.get("totalCount") or 0)
        items = data.get("jobs") or []
        for item in items:
            d = item.get("data", item)
            slug = d.get("slug") or d.get("req_id")
            location = d.get("full_location") or join(d.get("city"), d.get("country"))
            jobs[f"jibe:{slug}"] = Job(
                id=f"jibe:{slug}",
                company=company.name,
                title=str(d["title"]).strip(),
                location=location or "",
                url=f"{origin}/jobs/{slug}",
                posted_at=parse_date(d.get("posted_date") or d.get("create_date")),
                description=join(strip_html(d.get("description") or ""),
                                 "Qualifications: " + strip_html(d["qualifications"]) if d.get("qualifications") else "")
                or None,
                location_known=bool(location),
            )
        if not items or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")
