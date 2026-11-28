from urllib.parse import urlsplit

from ..models import FetchError, Job
from ._util import join, parse_date


def fetch(company, http, roles) -> list[Job]:
    p = urlsplit(company.careers_url or "")
    segs = [s for s in p.path.split("/") if s]
    if p.hostname != "jobs.ashbyhq.com" or not segs:
        raise FetchError(f"ashby: expected https://jobs.ashbyhq.com/<org>, got {company.careers_url}")
    data = http.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{segs[0]}?includeCompensation=false")
    jobs = []
    for j in data.get("jobs") or []:
        location = join(j.get("location"), *((s or {}).get("location") for s in j.get("secondaryLocations") or []))
        jobs.append(Job(id=f"ashby:{j['id']}", company=company.name, title=j["title"].strip(),
                        location=location, url=j["jobUrl"], posted_at=parse_date(j.get("publishedAt")),
                        description=j.get("descriptionPlain") or None, location_known=bool(location)))
    return jobs
