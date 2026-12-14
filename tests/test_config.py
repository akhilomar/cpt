import pytest

from watcher.config import ConfigError, fingerprint, load_companies, load_roles
from watcher.models import Company
from watcher.providers import PROVIDERS

ALL = set(PROVIDERS) | {"workday", "greenhouse", "jibe", "phenom", "sitemap"}


def write(tmp_path, text, name="c.yaml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_real_config_loads():
    roles = load_roles("config/roles.yaml")
    companies = load_companies("config/companies.yaml", providers=ALL)
    assert {c.name for c in companies} >= {"Adobe", "Airbnb", "PepsiCo", "Chevron", "Mastercard"}
    assert "data engineer" in roles.synonyms


@pytest.mark.parametrize("text,error", [
    ("companies: [{provider: workday}]", "'name' is required"),
    ("companies: [{name: A, provider: x, careers_url: https://a}]", "'provider'"),
    ("companies: [{name: A, provider: workday, careers_url: http://a}]", "https://"),
    ("companies: [{name: A, provider: workday, careers_url: https://a},"
     " {name: a, provider: workday, careers_url: https://b}]", "duplicate"),
    ("companies: [{name: A, provider: sitemap, careers_url: https://a}]", "url_pattern"),
    ("companies: [{name: A, enabled: maybe}]", "'enabled'"),
    ("companies: {}", "must be a list"),
    ("companies: [", "c.yaml"),
])
def test_company_validation(tmp_path, text, error):
    with pytest.raises(ConfigError, match=error):
        load_companies(write(tmp_path, text), providers=ALL)


def test_disabled_entry_needs_only_name(tmp_path):
    [c] = load_companies(write(tmp_path, "companies: [{name: M, enabled: false}]"), providers=ALL)
    assert not c.enabled


@pytest.mark.parametrize("old,new,error", [
    ("threshold: 88", "threshold: 120", "fuzzy.threshold"),
    ("review_threshold: 75", "review_threshold: 95", "fuzzy.review_threshold"),
    ("generic_min_keywords: 3 ", "generic_min_keywords: 0 ", "generic_min_keywords"),
    ("exclude: [", "exclude: 5\nunused: [", "'exclude'"),
])
def test_roles_validation(tmp_path, old, new, error):
    text = open("config/roles.yaml", encoding="utf-8").read()
    assert old in text
    with pytest.raises(ConfigError, match=error):
        load_roles(write(tmp_path, text.replace(old, new), "r.yaml"))


def test_fingerprint_includes_search_terms_for_workday_only():
    roles = load_roles("config/roles.yaml")
    gh = load_companies("config/companies.yaml", providers=ALL)[1]
    assert fingerprint(Company(name="W", provider="workday", careers_url="https://x"), roles).endswith(
        "data,etl,analytics,spark,snowflake")
    assert fingerprint(gh, roles) == "greenhouse|https://boards.greenhouse.io/airbnb"


def test_real_config_uses_registered_providers():
    load_companies("config/companies.yaml")  # the real registry, no stand-in


def test_provider_detected_from_job_board_url(tmp_path):
    [c] = load_companies(write(tmp_path, "companies: [{name: A, careers_url: https://boards.greenhouse.io/acme}]"))
    assert c.provider == "greenhouse"
    [c] = load_companies(write(tmp_path, "companies: [{name: B, careers_url: https://acme.wd5.myworkdayjobs.com/Ext}]"))
    assert c.provider == "workday"


def test_provider_required_for_official_career_sites(tmp_path):
    with pytest.raises(ConfigError, match="check-company"):
        load_companies(write(tmp_path, "companies: [{name: A, careers_url: https://careers.acme.com}]"))


def test_search_country_loaded():
    assert load_roles("config/roles.yaml").search_country == "India"


def test_profile_limits_companies_and_replaces_roles(tmp_path):
    companies = write(tmp_path, "companies: [{name: A, provider: workday, careers_url: https://a.wd1.myworkdayjobs.com/x},"
                                " {name: B, provider: workday, careers_url: https://b.wd1.myworkdayjobs.com/x}]")
    roles = write(tmp_path, open("config/roles.yaml", encoding="utf-8").read(), name="roles.yaml")
    write(tmp_path, "companies: [a]\nroles: [data analyst]\n", name="profile.yaml")
    assert [c.enabled for c in load_companies(companies, providers=ALL)] == [True, False]
    r = load_roles(roles)
    assert r.synonyms == ["data analyst"] and "data analyst" not in r.exclude and "intern" in r.exclude


def test_profile_unknown_company_fails(tmp_path):
    companies = write(tmp_path, "companies: [{name: A, enabled: false}]")
    write(tmp_path, "companies: [Nope]\n", name="profile.yaml")
    with pytest.raises(ConfigError, match="nope"):
        load_companies(companies, providers=ALL)
