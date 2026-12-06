"""myNextHire careers feed: every job in one response (careers_url: https://<tenant>.mynexthire.com)."""
import base64
import json
import re

from ..match import strip_html
from ..models import FetchError, Job
from ._util import join, parse_date

URL = re.compile(r"^https://([a-z0-9-]+)\.mynexthire\.com")


def job_url(origin: str, req_id) -> str:
    # The site's own "Apply now" links carry the job id in a base64 JSON parameter.
    p = {"pageType": "jd", "cvSource": "careers", "reqId": str(req_id),
         "requester": {"id": "", "code": "", "name": ""}, "page": "careers", "bufilter": -1, "customFields": []}
    return f"{origin}/employer/jobs?src=careers&p=" + base64.b64encode(json.dumps(p, separators=(",", ":")).encode()).decode()


def fetch(company, http, roles) -> list[Job]:
    m = URL.match(company.careers_url or "")
    if not m:
        raise FetchError(f"mynexthire: expected https://<tenant>.mynexthire.com, got {company.careers_url}")
    origin = m.group(0)
    data = http.post_json(f"{origin}/employer/careers/reqlist/get", {"source": "careers", "code": "", "filterByBuId": -1})
    jobs = []
    for r in data.get("reqDetailsBOList") or []:
        location = join(*(x.get("office") for x in r.get("locationList") or [])) or (r.get("location") or "")
        jobs.append(Job(
            id=f"mynexthire:{r['reqId']}", company=company.name, title=str(r["reqTitle"]).strip(), location=location,
            url=job_url(origin, r["reqId"]), posted_at=parse_date(r.get("approvedOn")),
            description=" ".join(strip_html(r.get("jdDisplay") or "").split()) or None, location_known=bool(location)))
    return jobs
