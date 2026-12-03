"""Atlassian's careers feed: every job in one response (careers_url: https://www.atlassian.com/company/careers)."""
from ..match import strip_html
from ..models import Job
from ._util import join

API = "https://www.atlassian.com/endpoint/careers/listings"


def fetch(company, http, roles) -> list[Job]:
    jobs = []
    for r in http.get_json(API):
        location = join(*r.get("locations") or [])
        desc = " ".join(strip_html(r.get(k) or "") for k in ("overview", "responsibilities", "qualifications"))
        jobs.append(Job(
            id=f"atlassian:{r['id']}", company=company.name, title=str(r["title"]).strip(), location=location,
            url=(r.get("portalJobPost") or {}).get("portalUrl") or r.get("applyUrl") or company.careers_url,
            posted_at=None,  # the feed only has an "updated" time, so pushes say "first seen"
            description=" ".join(desc.split()) or None, location_known=bool(location)))
    return jobs
