"""schema.org JobPosting blocks embedded in a careers page."""
import json
import re

from ..match import strip_html
from ..models import Details, Job
from ._util import join, parse_date

# ponytail: regex finds <script type="application/ld+json"> blocks; upgrade to html.parser if a
# site splits attributes oddly (single quotes, extra attributes before type).
SCRIPT = re.compile(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)


def postings(html: str) -> list[dict]:
    found = []
    for block in SCRIPT.findall(html):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        found += [i for i in items if isinstance(i, dict) and "JobPosting" in str(i.get("@type"))]
    return found


def location(posting: dict) -> str:
    places = posting.get("jobLocation") or []
    places = places if isinstance(places, list) else [places]
    parts = []
    for place in places:
        a = (place or {}).get("address") or {}
        a = a if isinstance(a, dict) else {"addressLocality": str(a)}
        country = a.get("addressCountry")
        country = country.get("name") if isinstance(country, dict) else country
        parts.append(", ".join(x for x in (a.get("addressLocality"), a.get("addressRegion"), country) if x))
    if posting.get("jobLocationType") == "TELECOMMUTE":
        parts.append("Remote")
    return join(*parts)


def to_details(posting: dict) -> Details:
    desc = posting.get("description")
    title = str(posting.get("title") or "").strip() or None
    return Details(title=title, description=strip_html(desc) if desc else None,
                   posted_at=parse_date(posting.get("datePosted")), location=location(posting) or None)


def page_details(job: Job, http) -> Details:
    """Details from the JobPosting JSON-LD on a job's own page."""
    found = postings(http.get_text(job.url, html=True))
    return to_details(found[0]) if found else Details()


def fetch(company, http, roles) -> list[Job]:
    jobs = []
    for p in postings(http.get_text(company.careers_url, html=True)):
        ident = p.get("identifier")
        ident = ident.get("value") if isinstance(ident, dict) else ident
        url = p.get("url") or company.careers_url
        d = to_details(p)
        jobs.append(Job(id=f"jsonld:{ident or url}", company=company.name, title=str(p.get("title", "")).strip(),
                        location=d.location or "", url=url, posted_at=d.posted_at, description=d.description,
                        location_known=bool(d.location)))
    return jobs
