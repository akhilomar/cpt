"""check-company: find a company's real hiring system and try its adapter."""
import re
from urllib.parse import urlsplit

from .config import load_companies, load_roles
from .http import Http
from .match import location_ok, match
from .models import Company, FetchError
from .providers import PROVIDERS
from .providers._util import origin

# (provider, regex). Each match is a canonical careers_url. Providers without a module are
# still detected, so check-company can say which adapter a company would need.
PATTERNS = [
    ("workday", r"https://[a-z0-9-]+\.wd\d+\.myworkdayjobs\.com(?:/[a-z]{2}-[A-Z]{2})?/(?!wday/)[A-Za-z0-9_-]+"),
    ("greenhouse", r"https://(?:boards|job-boards)\.greenhouse\.io/(?!embed/)[A-Za-z0-9_-]+"),
    ("lever", r"https://jobs\.lever\.co/[A-Za-z0-9_.-]+"),
    ("ashby", r"https://jobs\.ashbyhq\.com/[A-Za-z0-9_.%-]+"),
    ("jibe", r"https://[a-z0-9-]+\.jibeapply\.com"),
    ("smartrecruiters", r"https://(?:jobs|careers)\.smartrecruiters\.com/[A-Za-z0-9_-]+"),
    ("darwinbox", r"https://[a-z0-9-]+\.darwinbox\.(?:in|com)/ms/candidatev2/[A-Za-z0-9]+/careers/allJobs"),
    ("keka", r"https://[a-z0-9-]+\.keka\.com/careers"),
    ("oraclecloud", r"https://[a-z0-9.-]+/hcmUI/CandidateExperience/[a-z]{2}/sites/[A-Za-z0-9_]+"),
    ("successfactors", r"https://[a-z0-9.-]*successfactors\.(?:com|eu)/[^\s\"'<>\\]*"),
]
# Embedded forms that point at the same boards.
WORKDAY_CXS = re.compile(r"https://([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/wday/cxs/[^/\"']+/([A-Za-z0-9_-]+)")
GREENHOUSE_EMBED = re.compile(r"greenhouse\.io/(?:embed/job_board(?:/js)?\?for=|v1/boards/)([A-Za-z0-9_-]+)")


def candidates(text: str) -> list[tuple[str, str]]:
    found = []
    for provider, pattern in PATTERNS:
        for m in re.finditer(pattern, text):
            url = m.group(0).rstrip("/")
            if provider == "jibe":
                url += "/jobs"
            found.append((provider, url))
    for m in WORKDAY_CXS.finditer(text):
        found.append(("workday", f"https://{m.group(1)}.{m.group(2)}.myworkdayjobs.com/{m.group(3)}"))
    for m in GREENHOUSE_EMBED.finditer(text):
        found.append(("greenhouse", f"https://boards.greenhouse.io/{m.group(1)}"))
    return list(dict.fromkeys(found))


def phenom_selectors(page_url: str, html: str) -> dict:
    # ponytail: regex over the page's phApp JSON, not a JSON parse; upgrade to parsing the
    # phApp.ddo object if a Phenom tenant lays it out differently.
    sel = {}
    for key, name in (("lang", "locale"), ("country", "country")):
        m = re.search(rf'"{name}"\s*:\s*"([A-Za-z_]+)"', html)
        if m:
            sel[key] = m.group(1)
    segs = [s for s in urlsplit(page_url).path.split("/") if s]
    if len(segs) >= 2 and len(segs[0]) == 2 and len(segs[1]) == 2:
        sel["url_prefix"] = f"{segs[0]}/{segs[1]}"
    return sel


def discover(url: str, http: Http, out) -> list[tuple[str, str, dict]]:
    found = [(p, u, {}) for p, u in candidates(url)]
    if found:
        return found
    html = http.get_text(url, html=True)
    found = [(p, u, {}) for p, u in candidates(html)]
    if "phApp" in html or "/widgets" in html:
        found.append(("phenom", origin(url), phenom_selectors(url, html)))
    postings = html.count('"JobPosting"')
    if postings:
        out(f"JSON-LD: {postings} JobPosting block(s) on the page (provider: jsonld)")
    if "sitemap" in html.lower():
        out("sitemap: the page mentions a sitemap; provider sitemap needs selectors.url_pattern")
    if not found and not postings:
        out("playwright: needs selectors (item, title, link, location)")
    return found


def check(target: str, dump_dir=None, out=print) -> int:
    http = Http(dump_dir=dump_dir)
    roles = load_roles()
    company = next((c for c in load_companies() if c.name.casefold() == target.casefold()), None)
    name = company.name if company else (urlsplit(target).hostname or target)
    if company and company.provider and company.careers_url:
        if run_adapter(name, company.provider, company.careers_url, company.selectors, http, roles, out):
            return 0
    url = target if target.startswith("http") else (company.front_end if company else None)
    if not url:
        out("no URL to inspect")
        return 1
    try:
        found = discover(url, http, out)
    except FetchError as e:
        out(f"could not read {url}: {e}")
        return 1
    for provider, careers_url, _ in found:
        out(f"found: {provider} {careers_url}")
    for provider, careers_url, selectors in found:
        if run_adapter(name, provider, careers_url, selectors, http, roles, out):
            return 0
    out("no working hiring system found")
    return 1


def run_adapter(name, provider, careers_url, selectors, http, roles, out) -> bool:
    module = PROVIDERS.get(provider)
    if module is None:
        out(f"{provider}: adapter not built (deferred until a company needs it)")
        return False
    company = Company(name=name, provider=provider, careers_url=careers_url, selectors=selectors)
    try:
        jobs = module.fetch(company, http, roles)
    except FetchError as e:
        out(f"{provider} {careers_url}: {e}")
        return False
    out(f"\nprovider: {provider}\n  - name: {name}\n    provider: {provider}\n    careers_url: {careers_url}")
    if selectors:
        out(f"    selectors: {selectors}")
    india = [j for j in jobs if not j.location_known or location_ok(j.location, roles)]
    out(f"jobs: {len(jobs)} (India or unknown location: {len(india)})")
    details = getattr(module, "fetch_details", None)
    for job in jobs[:5]:
        get_desc = lambda j=job: j.description or (details(j, http).description if details else None)  # noqa: E731
        d = match(job.title, get_desc, roles)
        loc = "yes" if location_ok(job.location, roles) else ("unknown" if not job.location_known else "no")
        out(f"  {job.title} | {job.location} | india: {loc} | {d.result} ({d.rule} {d.score})")
    matched = [j for j in india if match(j.title, lambda j=j: j.description, roles).result == "accept"]
    out(f"would match now (India, no detail fetches): {len(matched)}")
    for job in matched[:10]:
        out(f"  + {job.title} | {job.location}")
    return True
