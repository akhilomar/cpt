import pytest

from tests.conftest import load_fixture, mock_http
from watcher.discover import candidates, discover

URLS = [
    ("https://adobe.wd5.myworkdayjobs.com/external_experienced", "workday",
     "https://adobe.wd5.myworkdayjobs.com/external_experienced"),
    ("https://acme.wd3.myworkdayjobs.com/en-US/External/job/Pune/X_R1", "workday",
     "https://acme.wd3.myworkdayjobs.com/en-US/External"),
    ("https://acme.wd1.myworkdayjobs.com/wday/cxs/acme/Careers/jobs", "workday",
     "https://acme.wd1.myworkdayjobs.com/Careers"),
    ("https://boards.greenhouse.io/airbnb", "greenhouse", "https://boards.greenhouse.io/airbnb"),
    ("https://boards.greenhouse.io/embed/job_board?for=stripe", "greenhouse",
     "https://boards.greenhouse.io/stripe"),
    ("https://jobs.lever.co/netflix", "lever", "https://jobs.lever.co/netflix"),
    ("https://jobs.ashbyhq.com/openai", "ashby", "https://jobs.ashbyhq.com/openai"),
    ("https://pepsico.jibeapply.com/jobs/123", "jibe", "https://pepsico.jibeapply.com/jobs"),
    ("https://jobs.smartrecruiters.com/Visa1", "smartrecruiters", "https://jobs.smartrecruiters.com/Visa1"),
    ("https://acme.darwinbox.in/ms/candidatev2/a1b2/careers/allJobs", "darwinbox",
     "https://acme.darwinbox.in/ms/candidatev2/a1b2/careers/allJobs"),
    ("https://acme.keka.com/careers", "keka", "https://acme.keka.com/careers"),
    ("https://x.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs", "oraclecloud",
     "https://x.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1"),
]


@pytest.mark.parametrize("url,provider,careers_url", URLS)
def test_url_patterns(url, provider, careers_url):
    assert (provider, careers_url) in candidates(url)


def test_front_end_with_embedded_workday_link():
    url = "https://careers.acme.com/search"
    http, _ = mock_http({("GET", url): [load_fixture("discover", "frontend-workday.html")]})
    found = discover(url, http, out=lambda s: None)
    assert found[0][:2] == ("workday", "https://acme.wd3.myworkdayjobs.com/en-US/External")


def test_phenom_front_end():
    url = "https://careers.mastercard.com/us/en/search-results"
    http, _ = mock_http({("GET", url): [load_fixture("discover", "frontend-phenom.html")]})
    [found] = discover(url, http, out=lambda s: None)
    assert found == ("phenom", "https://careers.mastercard.com",
                     {"lang": "en_us", "country": "us", "url_prefix": "us/en"})


def test_front_end_blocked_by_robots():
    url = "https://careers.acme.com/search"
    http, _ = mock_http({("GET", url): ["<html>"]}, robots="User-agent: *\nDisallow: /")
    with pytest.raises(Exception, match="robots"):
        discover(url, http, out=lambda s: None)
