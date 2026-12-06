"""Spire2Grow careers feed, the public API behind e.g. jobs.myntra.com
(careers_url: the job site; selectors: workspace, workflow, both sent by the site's own app)."""
from datetime import datetime, timezone

from ..match import strip_html
from ..models import FetchError, Job
from ._util import join, origin

API = "https://io.spire2grow.com/ies/v1/p/requisition/_search"
PAGE = 100
MAX_PAGES = 20


def fetch(company, http, roles) -> list[Job]:
    sel = company.selectors
    if not sel.get("workspace") or not sel.get("workflow"):
        raise FetchError("spire2grow: selectors workspace and workflow are required")
    headers = {"workspaceid": sel["workspace"], "workflowid": sel["workflow"], "language": "en"}
    jobs: dict[str, Job] = {}
    for page in range(1, MAX_PAGES + 1):
        data = http.get_json(API, headers=headers, params={"page": page, "size": PAGE, "selectedSortOrder": "desc",
                                                           "selectedSortField": "postedOn"})
        rows, total = data.get("entities") or [], int(data.get("total") or 0)
        for r in rows:
            location = join(*(x.get("fqLocationName") for x in r.get("jobLocation") or []))
            start = (r.get("jobPosting") or {}).get("startDate")
            jobs[r["displayId"]] = Job(
                id=f"spire2grow:{r['displayId']}", company=company.name, title=str(r["jobTitle"]).strip(),
                location=location, url=f"{origin(company.careers_url)}/jobs/{r['displayId']}",
                posted_at=datetime.fromtimestamp(start / 1000, timezone.utc).date() if start else None,
                description=" ".join(strip_html(r.get("jobDescription") or "").split()) or None,
                location_known=bool(location))
        if not rows or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")
