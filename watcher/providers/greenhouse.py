from urllib.parse import urlsplit

from ..match import strip_html
from ..models import FetchError, Job
from ._util import join, parse_date

HOSTS = ("boards.greenhouse.io", "job-boards.greenhouse.io")


def board_token(url: str) -> str:
    p = urlsplit(url or "")
    segs = [s for s in p.path.split("/") if s]
    if p.hostname not in HOSTS or not segs:
        raise FetchError(f"greenhouse: expected https://boards.greenhouse.io/<token>, got {url}")
    return segs[0]


def fetch(company, http, roles) -> list[Job]:
    token = board_token(company.careers_url)
    data = http.get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true")
    jobs = []
    for j in data.get("jobs") or []:
        location = join((j.get("location") or {}).get("name"),
                        *((o or {}).get("name") for o in j.get("offices") or []))
        jobs.append(Job(
            id=f"greenhouse:{j['id']}",
            company=company.name,
            title=j["title"].strip(),
            location=location,
            url=j["absolute_url"],
            posted_at=parse_date(j.get("first_published") or j.get("updated_at")),
            description=strip_html(j["content"]) if j.get("content") else None,
            location_known=bool(location),
        ))
    return jobs
