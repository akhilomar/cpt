"""Job URLs from a site's sitemap; details come from each page's JSON-LD."""
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

from ..models import FetchError, Job
from . import jsonld
from ._util import origin

def _locs(xml: str) -> tuple[str, list[str]]:
    try:
        root = ET.fromstring(xml.encode())  # bytes: a UTF-8 BOM is accepted
    except ET.ParseError as e:
        raise FetchError(f"sitemap: invalid XML ({e})") from e
    # Any namespace: SuccessFactors (PayU) still uses Google's old http://www.google.com/schemas/sitemap/0.9.
    local = lambda tag: tag.rsplit("}", 1)[-1]
    return local(root.tag), [e.text.strip() for e in root.iter() if local(e.tag) == "loc" and e.text]


def fetch(company, http, roles) -> list[Job]:
    pattern = re.compile(company.selectors["url_pattern"])
    kind, locs = _locs(http.get_text(company.selectors.get("sitemap") or origin(company.careers_url) + "/sitemap.xml",
                                     html=True))
    if kind == "sitemapindex":  # follow one level
        locs = [u for child in locs for u in _locs(http.get_text(child, html=True))[1]]
    jobs = []
    # ponytail: the job id is the page URL, so a site that renames a job's URL slug re-pushes it;
    # upgrade to a per-site id regex in selectors if that shows up.
    for url in dict.fromkeys(u for u in locs if pattern.search(u)):
        # The last path segment with a letter: Radancy URLs end in /<title>/<org id>/<job id>.
        slug = next((seg for seg in reversed(url.rstrip("/").split("/")) if re.search(r"[a-z]", seg, re.I)), url)
        if "title_segment" in company.selectors:  # e.g. Expedia: /job/<title>/<city>/<id>/ -> 1
            segs = [x for x in urlsplit(url).path.split("/") if x]
            i = int(company.selectors["title_segment"])
            slug = segs[i] if -len(segs) <= i < len(segs) else slug
        # shortcut: selectors.location fixes one location for every job (PayU: India-only site whose pages
        # have no JSON-LD), so generic titles get no description; parse the page's microdata if that matters.
        fixed = company.selectors.get("location", "")
        jobs.append(Job(id=f"sitemap:{url}", company=company.name, title=re.sub(r"[-_]+", " ", slug).strip(),
                        location=fixed, url=url, location_known=bool(fixed)))
    return jobs


fetch_details = jsonld.page_details
