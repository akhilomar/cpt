import re
from urllib.parse import urlsplit

from ..match import strip_html
from ..models import Details, FetchError, Job
from ._util import join, parse_date

PAGE = 20
MAX_PAGES = 100
ROW_CAP = 2000  # some tenants stop paging at offset 2000 and report total == 2000
SPACING = 2.0  # one request every 2 s per site: faster bursts get HTTP 429
HOST = re.compile(r"([a-z0-9-]+)(?:\.wd\d+)?\.myworkdayjobs\.com")  # NXP: nxp.myworkdayjobs.com, no wdN


def parse_url(url: str) -> tuple[str, str, str]:
    p = urlsplit(url or "")
    m = HOST.fullmatch(p.hostname or "")
    segs = [s for s in p.path.split("/") if s]
    if not m or not segs or segs[-1] in ("wday", "job"):
        raise FetchError(f"workday: expected https://<tenant>.<wdN>.myworkdayjobs.com/<site>, got {url}")
    return f"https://{p.hostname}", m.group(1), segs[-1]


def native_id(external_path: str) -> str:
    last = external_path.rstrip("/").rsplit("/", 1)[-1]
    return last.rsplit("_", 1)[1] if "_" in last else external_path


def fetch(company, http, roles) -> list[Job]:
    origin, tenant, site = parse_url(company.careers_url)
    api = f"{origin}/wday/cxs/{tenant}/{site}"
    jobs: dict[str, Job] = {}
    for term in roles.workday_search_terms:
        offset, total = 0, None
        while True:
            data = http.post_json(f"{api}/jobs", {"appliedFacets": {}, "limit": PAGE,
                                                  "offset": offset, "searchText": term},
                                  min_interval=SPACING)
            if total is None:  # later pages may report total 0, so read it once
                total = int(data.get("total") or 0)
                if total >= ROW_CAP:
                    raise FetchError(f"truncated at {ROW_CAP}; narrow workday_search_terms "
                                     f"({term!r} matched {total})")
            page = data.get("jobPostings") or []
            for p in page:
                if "externalPath" not in p or "title" not in p:  # Nasdaq 2026-12-08: only bulletFields
                    raise FetchError("workday sent jobs without title or link (stripped response)")
                path = p["externalPath"]
                location = (p.get("locationsText") or "").strip()
                job = Job(
                    id=f"workday:{native_id(path)}",
                    company=company.name,
                    title=p["title"].strip(),
                    location=location,
                    url=f"{origin}/{site}{path}",
                    location_known=bool(location) and not re.fullmatch(r"\d+ Locations", location),
                    native={"api": api, "path": path},
                )
                jobs.setdefault(job.id, job)
            offset += PAGE
            if not page or offset >= total:
                break
            if offset >= PAGE * MAX_PAGES:
                raise FetchError(f"truncated at {MAX_PAGES} pages ({term!r})")
    return list(jobs.values())


def fetch_details(job: Job, http) -> Details:
    # ponytail: field names (jobDescription, location, additionalLocations) are assumed,
    # not verified live (Workday answered 429); confirm with check-company --dump once it answers.
    data = http.get_json(job.native["api"] + job.native["path"], min_interval=SPACING)
    info = data.get("jobPostingInfo") or {}
    desc = info.get("jobDescription")
    return Details(
        description=strip_html(desc) if desc else None,
        posted_at=parse_date(info.get("startDate")),
        location=join(info.get("location"), *(info.get("additionalLocations") or [])) or None,
    )
