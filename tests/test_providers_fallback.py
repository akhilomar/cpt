from datetime import date

import pytest

from tests.conftest import load_fixture, mock_http
from watcher.config import load_roles
from watcher.models import Company, FetchError
from watcher.providers import ashby, jsonld, lever, playwright_adapter, sitemap

ROLES = load_roles("config/roles.yaml")


def test_lever():
    http, _ = mock_http({("GET", "https://api.lever.co/v0/postings/acme"): [load_fixture("lever", "sample-page1.json")]})
    [job] = lever.fetch(Company("Acme", "lever", "https://jobs.lever.co/acme"), http, ROLES)
    assert (job.id, job.location, job.posted_at) == ("lever:abc-1", "Bengaluru; Pune", date(2025, 11, 27))


def test_ashby():
    http, _ = mock_http({("GET", "https://api.ashbyhq.com/posting-api/job-board/acme"):
                         [load_fixture("ashby", "sample-page1.json")]})
    [job] = ashby.fetch(Company("Acme", "ashby", "https://jobs.ashbyhq.com/acme"), http, ROLES)
    assert (job.id, job.location) == ("ashby:u-1", "Remote - India; Hyderabad")


@pytest.mark.parametrize("module,url", [(lever, "https://example.com/x"), (ashby, "https://example.com/x")])
def test_bad_urls(module, url):
    with pytest.raises(FetchError):
        module.fetch(Company("Acme", "x", url), mock_http({})[0], ROLES)


def test_jsonld():
    url = "https://careers.acme.com/jobs"
    http, _ = mock_http({("GET", url): [load_fixture("jsonld", "sample.html")]})
    [job] = jsonld.fetch(Company("Acme", "jsonld", url), http, ROLES)
    assert (job.id, job.title, job.location) == ("jsonld:J-9", "ETL Developer", "Chennai, IN")
    assert job.description.strip() == "ETL with Airflow"


def test_sitemap_and_details():
    c = Company("Acme", "sitemap", "https://careers.acme.com", selectors={"url_pattern": "/job/"})
    http, _ = mock_http({("GET", "https://careers.acme.com/sitemap.xml"): [load_fixture("sitemap", "sitemap.xml")],
                         ("GET", "https://careers.acme.com/job/"): [load_fixture("sitemap", "job.html")]})
    [job] = sitemap.fetch(c, http, ROLES)
    assert (job.title, job.location_known) == ("etl developer 9", False)
    d = sitemap.fetch_details(job, http)
    assert (d.title, d.location, d.posted_at) == ("ETL Developer", "Chennai, IN", date(2026, 11, 25))


def test_playwright_needs_selectors_or_package():
    c = Company("Acme", "playwright", "https://careers.acme.com")
    with pytest.raises(FetchError, match="playwright"):
        playwright_adapter.fetch(c, mock_http({})[0], ROLES)


def test_sitemap_title_skips_numeric_segments():
    c = Company("Acme", "sitemap", "https://careers.acme.com", selectors={"url_pattern": "/job/"})
    xml = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
           'https://careers.acme.com/job/bengaluru/senior-data-engineer/38138/102796000304</loc></url></urlset>')
    http, _ = mock_http({("GET", "https://careers.acme.com/sitemap.xml"): ["﻿" + xml]})
    [job] = sitemap.fetch(c, http, ROLES)
    assert job.title == "senior data engineer"


class _El:
    def __init__(self, text="", href=None, kids=None, visible=True):
        self.text, self.href, self.kids, self.visible = text, href, kids or {}, visible

    def query_selector(self, s):
        return self.kids.get(s)

    def inner_text(self):
        return self.text

    def get_attribute(self, name):
        return self.href

    def is_visible(self):
        return self.visible

    def is_enabled(self):
        return True

    def dispatch_event(self, name):
        self.page.loaded += 1


class _Page:
    """A "load more" list: 2 items per click, 5 items; the button hides when all are shown, and
    the last item is drawn only after the button hides (Bain's timing)."""
    url = "https://careers.acme.com/jobs"

    def __init__(self):
        self.loaded, self.waits = 1, 0

    def goto(self, *a, **k):
        pass

    def wait_for_load_state(self, *a, **k):
        pass

    def wait_for_selector(self, *a, **k):
        pass

    def evaluate(self, *a):
        return str(self.loaded)

    def wait_for_function(self, *a, **k):
        pass

    def wait_for_timeout(self, ms):
        self.waits += 1

    def query_selector_all(self, s):
        shown = min(5, 2 * self.loaded) - (1 if self.loaded == 3 and self.waits < 3 else 0)
        return [_El(kids={"h4": _El(f" Data  Engineer {i}\n"), "a": _El(href=f"/job/{i}"),
                          ".loc": _El("Pune\nIndia")}) for i in range(shown)]

    def query_selector(self, s):
        btn = _El(visible=self.loaded < 3)
        btn.page = self
        return btn


def test_playwright_load_more_reads_every_item(monkeypatch):
    import sys
    import types
    page = _Page()
    browser = types.SimpleNamespace(new_page=lambda **k: page, close=lambda: None)
    pw = types.SimpleNamespace(chromium=types.SimpleNamespace(launch=lambda **k: browser))
    cm = type("CM", (), {"__enter__": lambda s: pw, "__exit__": lambda s, *a: None})
    fake = types.ModuleType("playwright.sync_api")
    fake.sync_playwright = lambda: cm()
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake)
    c = Company("Acme", "playwright", "https://careers.acme.com/jobs",
                selectors={"item": "li", "title": "h4", "link": "a", "location": ".loc", "next": "button"})
    jobs = playwright_adapter.fetch(c, mock_http({})[0], ROLES)
    assert [j.url for j in jobs] == [f"https://careers.acme.com/job/{i}" for i in range(5)]
    assert (jobs[0].title, jobs[0].location, jobs[0].id) == ("Data Engineer 0", "Pune India",
                                                             "playwright:https://careers.acme.com/job/0")


def test_sitemap_title_segment_picks_the_title_part():
    c = Company("Acme", "sitemap", "https://careers.acme.com",
                selectors={"url_pattern": "/job/", "title_segment": 1, "sitemap": "https://careers.acme.com/jobs.xml"})
    xml = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
           'https://careers.acme.com/job/senior-data-engineer/bengaluru-karnataka/R-111552/</loc></url></urlset>')
    http, _ = mock_http({("GET", "https://careers.acme.com/jobs.xml"): [xml]})
    [job] = sitemap.fetch(c, http, ROLES)
    assert job.title == "senior data engineer"


def test_sitemap_old_google_namespace_and_fixed_location():
    c = Company("PayU", "sitemap", "https://careers.payu.in", selectors={"url_pattern": "/job/", "location": "India"})
    xml = ('<urlset xmlns="http://www.google.com/schemas/sitemap/0.9"><url><loc>'
           'https://careers.payu.in/PayU/job/Bengaluru-Data-Engineer/3795780/</loc></url></urlset>')
    http, _ = mock_http({("GET", "https://careers.payu.in/sitemap.xml"): [xml]})
    [job] = sitemap.fetch(c, http, ROLES)
    assert (job.title, job.location, job.location_known) == ("Bengaluru Data Engineer", "India", True)
