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
