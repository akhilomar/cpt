from urllib.parse import urlsplit

from ..models import FetchError, Job
from ._util import join, parse_date


def fetch(company, http, roles) -> list[Job]:
    p = urlsplit(company.careers_url or "")
    segs = [s for s in p.path.split("/") if s]
    if p.hostname not in ("jobs.lever.co", "jobs.eu.lever.co") or not segs:
        raise FetchError(f"lever: expected https://jobs.lever.co/<company>, got {company.careers_url}")
    api = "api.eu.lever.co" if p.hostname == "jobs.eu.lever.co" else "api.lever.co"
    data = http.get_json(f"https://{api}/v0/postings/{segs[0]}?mode=json")
    if not isinstance(data, list):
        raise FetchError("lever: unexpected response")
    jobs = []
    for j in data:
        cats = j.get("categories") or {}
        location = join(cats.get("location"), *(cats.get("allLocations") or []))
        jobs.append(Job(id=f"lever:{j['id']}", company=company.name, title=j["text"].strip(),
                        location=location, url=j["hostedUrl"], posted_at=parse_date(j.get("createdAt")),
                        description=j.get("descriptionPlain") or None, location_known=bool(location)))
    return jobs
