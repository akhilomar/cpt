from ..models import FetchError, Job
from ._util import join, origin, parse_date
from .jsonld import page_details as fetch_details  # job pages carry JobPosting JSON-LD  # noqa: F401

PAGE = 100
MAX_PAGES = 50


def fetch(company, http, roles) -> list[Job]:
    base = origin(company.careers_url)
    sel = company.selectors
    prefix = sel.get("url_prefix", "global/en")
    jobs: dict[str, Job] = {}
    total = None
    for page in range(MAX_PAGES):
        body = {"lang": sel.get("lang", "en_global"), "country": sel.get("country", "global"),
                "ddoKey": "refineSearch", "pageName": "search-results", "siteType": "external",
                "jobs": True, "counts": True, "from": page * PAGE, "size": PAGE, "keywords": "",
                "selected_fields": {"country": [roles.search_country]} if roles.search_country else {}}
        data = http.post_json(f"{base}/widgets", body)
        rs = data.get("refineSearch") or {}
        if total is None:
            total = int(rs.get("totalHits") or 0)
        items = (rs.get("data") or {}).get("jobs") or []
        for j in items:
            location = (join(*j["multi_location"]) if j.get("multi_location")
                        else j.get("location") or join(j.get("city"), j.get("state"), j.get("country")))
            jobs[f"phenom:{j['jobId']}"] = Job(
                id=f"phenom:{j['jobId']}",
                company=company.name,
                title=str(j["title"]).strip(),
                location=location or "",
                url=f"{base}/{prefix}/job/{j['jobId']}",
                posted_at=parse_date(j.get("postedDate")),
                location_known=bool(location),
                native={"apply_url": j.get("applyUrl")},
            )
        if not items or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")
