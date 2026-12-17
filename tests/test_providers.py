import json
from datetime import date

import pytest

from tests.conftest import load_fixture, mock_http
from watcher.config import load_roles
from watcher.models import Company, FetchError
from watcher.providers import greenhouse, jibe, phenom, workday

ROLES = load_roles("config/roles.yaml")
ONE_TERM = type(ROLES)(**{**ROLES.__dict__, "workday_search_terms": ["data"]})


def company(provider, url, **kw):
    return Company(name="Acme", provider=provider, careers_url=url, **kw)


def test_greenhouse():
    http, calls = mock_http({("GET", "https://boards-api.greenhouse.io/v1/boards/airbnb/jobs"):
                             [load_fixture("greenhouse", "airbnb.json")]})
    jobs = greenhouse.fetch(company("greenhouse", "https://boards.greenhouse.io/airbnb"), http, ROLES)
    assert calls[0][1].endswith("content=true")
    first = jobs[0]
    assert (first.id, first.title, first.location) == ("greenhouse:4012345", "Senior Data Engineer",
                                                       "Bangalore, India; Bangalore")
    assert first.posted_at == date(2026, 11, 20)
    assert "Spark & Airflow" in first.description and "<p>" not in first.description
    assert jobs[1].description is None


def test_greenhouse_bad_url():
    with pytest.raises(FetchError, match="greenhouse"):
        greenhouse.fetch(company("greenhouse", "https://example.com/x"), mock_http({})[0], ROLES)


WD_API = "https://adobe.wd5.myworkdayjobs.com/wday/cxs/adobe/external_experienced"
WD_URL = "https://adobe.wd5.myworkdayjobs.com/external_experienced"


def test_workday_paging_ids_and_locations():
    http, calls = mock_http({("POST", WD_API + "/jobs"): [load_fixture("workday", "adobe-page1.json"),
                                                          load_fixture("workday", "adobe-page2.json")]})
    jobs = workday.fetch(company("workday", WD_URL), http, ONE_TERM)
    assert len(jobs) == 25  # page 2 reports total 0, paging still uses page 1's total
    assert json.loads(calls[1][2])["offset"] == 20
    assert jobs[0].id == "workday:R1000"
    assert jobs[0].url == WD_URL + "/job/Bangalore/Data-Engineer-0_R1000"
    assert jobs[0].location_known and not jobs[1].location_known
    assert http.slept["t"] == pytest.approx(workday.SPACING)


def test_workday_merges_passes_by_id():
    page = load_fixture("workday", "adobe-page2.json") | {"total": 5}
    http, _ = mock_http({("POST", WD_API + "/jobs"): [page, page]})
    two_terms = type(ROLES)(**{**ROLES.__dict__, "workday_search_terms": ["data", "etl"]})
    assert len(workday.fetch(company("workday", WD_URL), http, two_terms)) == 5


def test_workday_truncation_raises():
    http, _ = mock_http({("POST", WD_API + "/jobs"): [{"total": 2000, "jobPostings": []}]})
    with pytest.raises(FetchError, match="truncated at 2000"):
        workday.fetch(company("workday", WD_URL), http, ONE_TERM)


def test_workday_stripped_postings_raise():
    http, _ = mock_http({("POST", WD_API + "/jobs"): [{"total": 1, "jobPostings": [{"bulletFields": ["R1"]}]}]})
    with pytest.raises(FetchError, match="stripped"):
        workday.fetch(company("workday", WD_URL), http, ONE_TERM)


def test_workday_page_failure_raises():
    http, _ = mock_http({("POST", WD_API + "/jobs"): [load_fixture("workday", "adobe-page1.json"),
                                                      404]})
    with pytest.raises(FetchError, match="HTTP 404"):
        workday.fetch(company("workday", WD_URL), http, ONE_TERM)


def test_workday_bad_url():
    with pytest.raises(FetchError, match="workday"):
        workday.fetch(company("workday", "https://chevron.wd5.myworkdayjobs.com/"), mock_http({})[0], ROLES)


def test_workday_details():
    http, _ = mock_http({("POST", WD_API + "/jobs"): [load_fixture("workday", "adobe-page1.json"),
                                                      load_fixture("workday", "adobe-page2.json")],
                         ("GET", WD_API + "/job/"): [load_fixture("workday", "adobe-detail.json")]})
    job = workday.fetch(company("workday", WD_URL), http, ONE_TERM)[1]
    d = workday.fetch_details(job, http)
    assert (d.posted_at, d.location) == (date(2026, 11, 27), "Singapore; Bangalore")
    assert "Spark" in d.description


JIBE_API = "https://pepsico.jibeapply.com/api/jobs"


def test_jibe():
    http, calls = mock_http({("GET", JIBE_API): [load_fixture("jibe", "pepsico-page1.json"),
                                                 load_fixture("jibe", "pepsico-page2.json")]})
    jobs = jibe.fetch(company("jibe", "https://pepsico.jibeapply.com/jobs"), http, ROLES)
    assert [j.id for j in jobs] == ["jibe:334455", "jibe:334456", "jibe:334457"]
    assert jobs[0].location == "Hyderabad, Telangana, India"
    assert jobs[1].location == "Purchase; United States"
    assert jobs[0].url == "https://pepsico.jibeapply.com/jobs/334455"
    assert "page=2" in calls[1][1]


def test_jibe_page_failure_raises():
    http, _ = mock_http({("GET", JIBE_API): [load_fixture("jibe", "pepsico-page1.json"), 500, 500, 500, 500]})
    with pytest.raises(FetchError, match="HTTP 500"):
        jibe.fetch(company("jibe", "https://pepsico.jibeapply.com/jobs"), http, ROLES)


PHENOM = "https://careers.mastercard.com"


def test_phenom():
    http, calls = mock_http({("POST", PHENOM + "/widgets"): [load_fixture("phenom", "mastercard-page1.json"),
                                                             load_fixture("phenom", "mastercard-page2.json")]})
    c = company("phenom", PHENOM, selectors={"lang": "en_us", "country": "us", "url_prefix": "us/en"})
    jobs = phenom.fetch(c, http, ROLES)
    assert [j.id for j in jobs] == ["phenom:R-1", "phenom:R-2"]
    assert jobs[0].location == "Pune; Maharashtra; India"
    assert jobs[0].url == PHENOM + "/us/en/job/R-1"
    assert jobs[0].posted_at == date(2026, 11, 26)
    assert json.loads(calls[1][2])["from"] == 100


def test_phenom_page_failure_raises():
    http, _ = mock_http({("POST", PHENOM + "/widgets"): [load_fixture("phenom", "mastercard-page1.json"), 404]})
    with pytest.raises(FetchError):
        phenom.fetch(company("phenom", PHENOM), http, ROLES)


@pytest.mark.parametrize("module,url,route,fixture", [
    (greenhouse, "https://boards.greenhouse.io/airbnb",
     ("GET", "https://boards-api.greenhouse.io/v1/boards/airbnb/jobs"), "greenhouse/live-airbnb.json"),
    (jibe, "https://pepsico.jibeapply.com/jobs", ("GET", JIBE_API), "jibe/live-pepsico.json"),
    (phenom, PHENOM, ("POST", PHENOM + "/widgets"), "phenom/live-mastercard.json"),
])
def test_live_recordings_parse(module, url, route, fixture):
    """Trimmed responses recorded with check-company --dump on 2026-11-28."""
    provider, name = fixture.split("/")
    http, _ = mock_http({route: [load_fixture(provider, name)]})
    jobs = module.fetch(company(provider, url), http, ROLES)
    assert len(jobs) == 10 and len({j.id for j in jobs}) == 10
    assert all(j.title and j.url.startswith("https://") for j in jobs)
    assert any("India" in j.location for j in jobs) or provider == "jibe"


def test_search_country_sent_to_jibe_and_phenom():
    india = type(ROLES)(**{**ROLES.__dict__, "search_country": "India"})
    http, calls = mock_http({("GET", JIBE_API): [load_fixture("jibe", "pepsico-page2.json") | {"totalCount": 1}],
                             ("POST", PHENOM + "/widgets"): [load_fixture("phenom", "mastercard-page2.json")
                                                             | {"refineSearch": {"totalHits": 1, "data": {"jobs": []}}}]})
    jibe.fetch(company("jibe", "https://pepsico.jibeapply.com/jobs"), http, india)
    phenom.fetch(company("phenom", PHENOM), http, india)
    assert "country=India" in calls[0][1]
    assert json.loads(calls[1][2])["selected_fields"] == {"country": ["India"]}


ORACLE = "https://jpmc.fa.oraclecloud.com/hcmRestApi/resources/latest/"
ORACLE_SITE = "https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001"


def test_oraclecloud_filters_by_country_and_pages():
    from watcher.providers import oraclecloud
    facets = {"items": [{"locationsFacet": [{"Id": 1, "Name": "United States"}, {"Id": 7, "Name": "India"}]}]}
    page1 = {"items": [{"TotalJobsCount": 2, "requisitionList": [
        {"Id": "11", "Title": "Data Engineer III", "PostedDate": "2026-11-27",
         "PrimaryLocation": "Bengaluru, Karnataka, India", "secondaryLocations": [{"Name": "Mumbai, India"}]}]}]}
    page2 = {"items": [{"TotalJobsCount": 2, "requisitionList": [
        {"Id": "12", "Title": "Analyst", "PostedDate": "2026-11-26", "PrimaryLocation": ""}]}]}
    detail = {"items": [{"Title": "Data Engineer III", "ExternalDescriptionStr": "<p>Build Spark pipelines</p>",
                         "ExternalQualificationsStr": "<li>Airflow</li>", "ExternalPostedStartDate": "2026-11-27T15:28:10+00:00",
                         "PrimaryLocation": "Bengaluru, Karnataka, India"}]}
    http, calls = mock_http({("GET", ORACLE + "recruitingCEJobRequisitions"): [facets, page1, page2],
                             ("GET", ORACLE + "recruitingCEJobRequisitionDetails"): [detail]})
    jobs = oraclecloud.fetch(company("oraclecloud", ORACLE_SITE), http, ROLES)
    assert "selectedLocationsFacet%3D7" in calls[1][1] and "offset%3D200" in calls[2][1]
    assert [j.id for j in jobs] == ["oraclecloud:11", "oraclecloud:12"]
    assert jobs[0].location == "Bengaluru, Karnataka, India; Mumbai, India"
    assert jobs[0].url == ORACLE_SITE + "/job/11" and jobs[0].posted_at == date(2026, 11, 27)
    assert jobs[1].location_known is False and jobs[0].description is None
    d = oraclecloud.fetch_details(jobs[0], http)
    assert d.description == "Build Spark pipelines Qualifications: Airflow" and d.posted_at == date(2026, 11, 27)
    assert 'Id%3D%2211%22' in calls[3][1]


def test_oraclecloud_bad_url_and_provider_detected():
    from watcher.config import detect_provider
    from watcher.providers import PROVIDERS, oraclecloud
    with pytest.raises(FetchError, match="oraclecloud"):
        oraclecloud.fetch(company("oraclecloud", "https://example.com/x"), mock_http({})[0], ROLES)
    assert detect_provider(ORACLE_SITE, PROVIDERS) == "oraclecloud"


def test_amazon_pages_country_and_dates():
    from watcher.providers import amazon
    row = lambda i: {"id_icims": str(i), "title": f"Data Engineer {i}", "normalized_location": "Bengaluru, Karnataka, IND",
                     "job_path": f"/en/jobs/{i}/de", "posted_date": "December  1, 2026", "description": "<p>Spark</p>",
                     "basic_qualifications": "- SQL<br/>- Airflow", "preferred_qualifications": ""}
    http, calls = mock_http({("GET", amazon.API): [{"hits": 3, "jobs": [row(1), row(2)]}, {"hits": 3, "jobs": [row(3)]}]})
    jobs = amazon.fetch(company("amazon", "https://www.amazon.jobs"), http, ROLES)
    assert "country=IND" in calls[0][1] and "offset=100" in calls[1][1]
    j = jobs[0]
    assert [x.id for x in jobs] == ["amazon:1", "amazon:2", "amazon:3"]
    assert (j.location, j.url, j.posted_at) == ("Bengaluru, Karnataka, India", "https://www.amazon.jobs/en/jobs/1/de",
                                                date(2026, 12, 1))
    assert j.description == "Spark; Basic qualifications: - SQL - Airflow"


def test_atlassian_single_feed():
    from watcher.providers import atlassian
    feed = [{"id": 7, "title": "Senior Data Platform Engineer", "locations": ["Bengaluru - India", "Remote - Remote"],
             "overview": "<p>Hi</p>", "qualifications": "<p>Spark</p>", "portalJobPost": {"portalUrl": "https://x/7"}}]
    http, _ = mock_http({("GET", atlassian.API): [feed]})
    [j] = atlassian.fetch(company("atlassian", "https://www.atlassian.com/company/careers"), http, ROLES)
    assert (j.id, j.location, j.url, j.posted_at) == ("atlassian:7", "Bengaluru - India; Remote - Remote", "https://x/7", None)
    assert j.description == "Hi Spark"


def test_smartrecruiters_list_and_details():
    from watcher.providers import smartrecruiters as sr
    api = sr.API + "/PHONEPELIMITED/postings"
    page = {"totalFound": 1, "content": [{"id": "100", "name": "Data Engineer", "releasedDate": "2026-12-03T12:09:59Z",
                                          "location": {"city": "Bengaluru", "region": "Karnataka", "country": "in"}}]}
    detail = {"name": "Data Engineer", "releasedDate": "2026-12-03T12:09:59Z", "jobAd": {"sections": {
        "jobDescription": {"text": "<p>Build Kafka pipelines</p>"}, "qualifications": {"text": "<li>Spark</li>"}}}}
    http, calls = mock_http({("GET", api): [page], ("GET", api + "/100"): [detail]})
    [j] = sr.fetch(company("smartrecruiters", "https://jobs.smartrecruiters.com/PHONEPELIMITED"), http, ROLES)
    assert "country=in" in calls[0][1]
    assert (j.id, j.location, j.url, j.posted_at) == ("smartrecruiters:100", "Bengaluru; Karnataka; India",
                                                      "https://jobs.smartrecruiters.com/PHONEPELIMITED/100", date(2026, 12, 3))
    assert sr.fetch_details(j, http).description == "Build Kafka pipelines Qualifications: Spark"
    with pytest.raises(FetchError, match="smartrecruiters"):
        sr.company_id("https://example.com/x")


def test_mynexthire_feed():
    from watcher.providers import mynexthire
    feed = {"reqDetailsBOList": [{"reqId": 7403, "reqTitle": "Data Engineer 2 ", "location": "Bengaluru",
                                  "locationList": [{"office": "Bengaluru"}, {"office": "Mumbai"}],
                                  "approvedOn": "2026-12-03T11:14:31.973+0000", "jdDisplay": "<p>Spark</p>"}]}
    http, calls = mock_http({("POST", "https://angelone.mynexthire.com/employer/careers/reqlist/get"): [feed]})
    [j] = mynexthire.fetch(company("mynexthire", "https://angelone.mynexthire.com"), http, ROLES)
    assert (j.id, j.title, j.location, j.posted_at, j.description) == (
        "mynexthire:7403", "Data Engineer 2", "Bengaluru; Mumbai", date(2026, 12, 3), "Spark")
    assert j.url.startswith("https://angelone.mynexthire.com/employer/jobs?src=careers&p=eyJwYWdlVHlwZSI6ImpkIi")
    with pytest.raises(FetchError, match="mynexthire"):
        mynexthire.fetch(company("mynexthire", "https://example.com"), http, ROLES)


def test_spire2grow_pages_until_total():
    from watcher.providers import spire2grow
    row = lambda n: {"displayId": str(n), "jobTitle": f"Job {n}", "jobDescription": "<p>Kafka</p>",  # noqa: E731
                     "jobLocation": [{"fqLocationName": "Bangalore, Karnataka, India"}],
                     "jobPosting": {"startDate": 1796374402000}}
    pages = [{"total": 101, "entities": [row(n) for n in range(100)]}, {"total": 101, "entities": [row(100)]}]
    http, calls = mock_http({("GET", spire2grow.API): pages})
    c = company("spire2grow", "https://jobs.myntra.com", selectors={"workspace": "W", "workflow": "F"})
    jobs = spire2grow.fetch(c, http, ROLES)
    assert len(jobs) == 101 and len(calls) == 2
    assert (jobs[0].id, jobs[0].url, jobs[0].location, jobs[0].description) == (
        "spire2grow:0", "https://jobs.myntra.com/jobs/0", "Bangalore, Karnataka, India", "Kafka")
    with pytest.raises(FetchError, match="workspace"):
        spire2grow.fetch(company("spire2grow", "https://jobs.myntra.com"), http, ROLES)


def test_eightfold_pages_until_count():
    from watcher.providers import eightfold
    api = "https://careers.micron.com/api/pcsx/search"
    row = lambda i: {"id": i, "name": " Sr Data Engineer ", "locations": ["Hyderabad, Telangana, India"],
                     "postedTs": 1797206400, "positionUrl": f"/careers/job/{i}"}
    http, calls = mock_http({("GET", api): [{"data": {"count": 2, "positions": [row(1)]}},
                                            {"data": {"count": 2, "positions": [row(2)]}}]})
    jobs = eightfold.fetch(company("eightfold", "https://careers.micron.com/careers"), http, ROLES)
    assert "domain=micron.com" in calls[0][1] and "start=10" in calls[1][1]
    assert [(j.id, j.title, j.url, j.posted_at.year) for j in jobs] == [
        ("eightfold:1", "Sr Data Engineer", "https://careers.micron.com/careers/job/1", 2026),
        ("eightfold:2", "Sr Data Engineer", "https://careers.micron.com/careers/job/2", 2026)]


def test_workday_url_without_wd_number():
    assert workday.parse_url("https://nxp.myworkdayjobs.com/careers") == ("https://nxp.myworkdayjobs.com", "nxp", "careers")
