"""Oracle Recruiting Cloud (careers_url: https://<host>/hcmUI/CandidateExperience/<lang>/sites/<site>)."""
import re

from ..match import strip_html
from ..models import Details, FetchError, Job
from ._util import join, parse_date

PAGE = 200
MAX_PAGES = 50
URL = re.compile(r"^https://([a-z0-9.-]+)/hcmUI/CandidateExperience/([a-z]{2})/sites/([A-Za-z0-9_]+)")


def parse(url: str) -> tuple[str, str, str]:
    m = URL.match(url or "")
    if not m:
        raise FetchError(f"oraclecloud: expected https://<host>/hcmUI/CandidateExperience/<lang>/sites/<site>, got {url}")
    return m.groups()


def _search(http, host, finder):
    data = http.get_json(f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions",
                         params={"onlyData": "true", "expand": "requisitionList.secondaryLocations",
                                 "finder": f"findReqs;{finder}"})
    items = data.get("items") or []
    if not items:
        raise FetchError("oraclecloud: empty search response")
    return items[0]


def fetch(company, http, roles) -> list[Job]:
    host, lang, site = parse(company.careers_url)
    base = f"siteNumber={site}"
    if roles.search_country:  # verified 2026-11-29: JPMC "India" facet = 277 jobs, same as the site
        facets = _search(http, host, f"{base},facetsList=LOCATIONS,limit=1").get("locationsFacet") or []
        country = next((f["Id"] for f in facets if str(f.get("Name")).casefold() == roles.search_country.casefold()), None)
        if country:
            base += f",selectedLocationsFacet={country}"
    jobs: dict[str, Job] = {}
    for page in range(MAX_PAGES):
        res = _search(http, host, f"{base},limit={PAGE},offset={page * PAGE},sortBy=POSTING_DATES_DESC")
        total = int(res.get("TotalJobsCount") or 0)
        rows = res.get("requisitionList") or []
        for r in rows:
            location = join(r.get("PrimaryLocation"), *(s.get("Name") for s in r.get("secondaryLocations") or []))
            jobs[f"oraclecloud:{r['Id']}"] = Job(
                id=f"oraclecloud:{r['Id']}",
                company=company.name,
                title=str(r["Title"]).strip(),
                location=location,
                url=f"https://{host}/hcmUI/CandidateExperience/{lang}/sites/{site}/job/{r['Id']}",
                posted_at=parse_date(r.get("PostedDate")),
                description=None,  # the list only has a one-line teaser; fetch_details has the posting
                location_known=bool(location),
            )
        if not rows or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")


def fetch_details(job: Job, http) -> Details:
    host, _, site = parse(job.url)
    data = http.get_json(f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails",
                         params={"expand": "all", "onlyData": "true",
                                 "finder": f'ById;Id="{job.id.split(":", 1)[1]}",siteNumber={site}'})
    d = (data.get("items") or [{}])[0]
    parts = [strip_html(d.get("ExternalDescriptionStr") or "")]
    for label, key in (("Responsibilities", "ExternalResponsibilitiesStr"), ("Qualifications", "ExternalQualificationsStr")):
        if d.get(key):
            parts.append(f"{label}: {strip_html(d[key])}")
    return Details(title=d.get("Title"), description=" ".join(" ".join(parts).split()) or None,
                   posted_at=parse_date(d.get("ExternalPostedStartDate")), location=d.get("PrimaryLocation"))
