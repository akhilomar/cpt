"""Headless render + CSS selectors from companies.yaml, for portals with no JSON or JSON-LD."""
from urllib.parse import urljoin

from ..models import FetchError, Job

MAX_PAGES = 10


def fetch(company, http, roles) -> list[Job]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise FetchError("playwright not installed") from e
    sel = company.selectors
    missing = [k for k in ("item", "title", "link") if not sel.get(k)]
    if missing:
        raise FetchError(f"playwright: selectors missing: {', '.join(missing)}")
    if not http.allowed(company.careers_url):
        raise FetchError(f"blocked by robots.txt {company.careers_url}")
    jobs: dict[str, Job] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(user_agent=http.client.headers["User-Agent"])
        try:
            page.goto(company.careers_url, wait_until="networkidle")
            for n in range(MAX_PAGES):
                for item in page.query_selector_all(sel["item"]):
                    title, link = item.query_selector(sel["title"]), item.query_selector(sel["link"])
                    if not title or not link or not link.get_attribute("href"):
                        continue
                    url = urljoin(page.url, link.get_attribute("href"))
                    loc_el = item.query_selector(sel["location"]) if sel.get("location") else None
                    location = loc_el.inner_text().strip() if loc_el else ""
                    jobs[url] = Job(id=f"playwright:{url}", company=company.name, title=title.inner_text().strip(),
                                    location=location, url=url, location_known=bool(location))
                nxt = page.query_selector(sel["next"]) if sel.get("next") else None
                if not nxt:
                    return list(jobs.values())
                if n == MAX_PAGES - 1:
                    raise FetchError(f"truncated at {MAX_PAGES} pages")
                nxt.click()
                page.wait_for_load_state("networkidle")
        finally:
            browser.close()
    return list(jobs.values())
