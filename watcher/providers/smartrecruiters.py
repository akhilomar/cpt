"""SmartRecruiters public postings API (careers_url: https://jobs.smartrecruiters.com/<CompanyId>)."""
import re

from ..match import strip_html
from ..models import Details, FetchError, Job
from ._util import country_code, join, parse_date

API = "https://api.smartrecruiters.com/v1/companies"
PAGE = 100
MAX_PAGES = 50


def company_id(url: str) -> str:
    m = re.match(r"^https://(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9_-]+)", url or "")
    if not m:
        raise FetchError(f"smartrecruiters: expected https://jobs.smartrecruiters.com/<company>, got {url}")
    return m.group(1)


def fetch(company, http, roles) -> list[Job]:
    cid = company_id(company.careers_url)
    params = {"limit": PAGE}
    if code := country_code(roles):  # verified 2026-12-03: PhonePe country=in gives 177 jobs
        params["country"] = code
    jobs: dict[str, Job] = {}
    for page in range(MAX_PAGES):
        data = http.get_json(f"{API}/{cid}/postings", params={**params, "offset": page * PAGE})
        total, rows = int(data.get("totalFound") or 0), data.get("content") or []
        for r in rows:
            loc = r.get("location") or {}
            location = join(loc.get("city"), loc.get("region"), {"in": "India"}.get(loc.get("country"), loc.get("country")),
                            "Remote" if loc.get("remote") else "")
            jobs[f"smartrecruiters:{r['id']}"] = Job(
                id=f"smartrecruiters:{r['id']}", company=company.name, title=str(r["name"]).strip(), location=location,
                url=f"https://jobs.smartrecruiters.com/{cid}/{r['id']}", posted_at=parse_date(r.get("releasedDate")),
                description=None, location_known=bool(location))  # the list has no description; fetch_details does
        if not rows or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")


def fetch_details(job: Job, http) -> Details:
    cid = company_id(job.url)
    d = http.get_json(f"{API}/{cid}/postings/{job.id.split(':', 1)[1]}")
    sections = (d.get("jobAd") or {}).get("sections") or {}
    parts = [strip_html((sections.get("jobDescription") or {}).get("text") or "")]
    if q := (sections.get("qualifications") or {}).get("text"):
        parts.append("Qualifications: " + strip_html(q))
    return Details(title=d.get("name"), description=" ".join(" ".join(parts).split()) or None,
                   posted_at=parse_date(d.get("releasedDate")), location=None)
