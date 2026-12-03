"""amazon.jobs search feed (careers_url: https://www.amazon.jobs)."""
import re
from datetime import datetime

from ..match import strip_html
from ..models import FetchError, Job
from ._util import country_code, join

API = "https://www.amazon.jobs/en/search.json"
PAGE = 100
MAX_PAGES = 60


def _date(s):
    try:
        return datetime.strptime(" ".join(str(s).split()), "%B %d, %Y").date()
    except ValueError:
        return None


def fetch(company, http, roles) -> list[Job]:
    params = {"result_limit": PAGE, "sort": "recent"}
    if code := country_code(roles, iso3=True):  # verified 2026-12-03: country=IND gives 2002 India jobs
        params["country"] = code
    jobs: dict[str, Job] = {}
    for page in range(MAX_PAGES):
        data = http.get_json(API, params={**params, "offset": page * PAGE})
        total, rows = int(data.get("hits") or 0), data.get("jobs") or []
        for r in rows:
            desc = join(strip_html(r.get("description") or ""),
                        "Basic qualifications: " + strip_html(r["basic_qualifications"]) if r.get("basic_qualifications") else "",
                        "Preferred qualifications: " + strip_html(r["preferred_qualifications"]) if r.get("preferred_qualifications") else "")
            # "Bengaluru, Karnataka, IND": spell the country so the India location check sees it
            location = re.sub(r"\bIND$", "India", r.get("normalized_location") or r.get("location") or "")
            jobs[f"amazon:{r['id_icims']}"] = Job(
                id=f"amazon:{r['id_icims']}", company=company.name, title=str(r["title"]).strip(), location=location,
                url="https://www.amazon.jobs" + r["job_path"], posted_at=_date(r.get("posted_date")),
                description=" ".join(desc.split()) or None, location_known=bool(location))
        if not rows or len(jobs) >= total:
            return list(jobs.values())
    raise FetchError(f"truncated at {MAX_PAGES} pages")
