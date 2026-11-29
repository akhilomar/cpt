"""Headless render + CSS selectors from companies.yaml, for portals with no JSON or JSON-LD."""
from urllib.parse import urljoin

from ..models import FetchError, Job
from .jsonld import page_details as fetch_details  # used when a job page carries JSON-LD  # noqa: F401

MAX_PAGES = 30  # Bain needs 11 "Load more" clicks for ~108 roles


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

    def read(page):
        for item in page.query_selector_all(sel["item"]):
            title, link = item.query_selector(sel["title"]), item.query_selector(sel["link"])
            if not title or not link or not link.get_attribute("href"):
                continue
            url = urljoin(page.url, link.get_attribute("href"))
            loc_el = item.query_selector(sel["location"]) if sel.get("location") else None
            location = " ".join(loc_el.inner_text().split()) if loc_el else ""
            jobs[url] = Job(id=f"playwright:{url}", company=company.name, title=" ".join(title.inner_text().split()),
                            location=location, url=url, location_known=bool(location))

    with sync_playwright() as pw:
        try:  # GitHub's runners ship Google Chrome, which saves downloading a browser each run
            browser = pw.chromium.launch(channel="chrome")
        except Exception:
            browser = pw.chromium.launch()
        page = browser.new_page(user_agent=http.client.headers["User-Agent"])
        try:
            # Wait for the job list, not "network idle": some sites (Thoughtworks from GitHub) never go idle.
            page.goto(company.careers_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector(sel["item"], state="attached", timeout=60000)
            read(page)
            for n in range(MAX_PAGES):
                nxt = page.query_selector(sel["next"]) if sel.get("next") else None
                if not nxt or not nxt.is_visible() or not nxt.is_enabled():
                    if n:  # the last "load more" can hide its button before the final items are drawn
                        page.wait_for_timeout(1500)
                        read(page)
                    return list(jobs.values())
                nxt.dispatch_event("click")  # a cookie banner can cover the button; a real click would time out
                page.wait_for_load_state("networkidle")
                # shortcut: fixed 1.5 s for the list to redraw after "next"; upgrade to waiting for the
                # first item to change if a site redraws slower and pages get skipped.
                page.wait_for_timeout(1500)
                read(page)
            raise FetchError(f"truncated at {MAX_PAGES} pages")
        finally:
            browser.close()
    return list(jobs.values())
