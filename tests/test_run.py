import json
from datetime import timedelta
from types import SimpleNamespace

import pytest

from tests.conftest import NOW, FakeSend, mock_http
from watcher import notify, runner
from watcher.models import Details, FetchError, Job
from watcher.providers import PROVIDERS


def job(n, title="Data Engineer", location="Pune, India", known=True):
    return Job(id=f"fake:{n}", company="Acme", title=title, location=location,
               url=f"https://acme.example/jobs/{n}", location_known=known)


class Fake(SimpleNamespace):
    """Fake adapter: .jobs is a list, or an Exception to raise."""
    def fetch(self, company, http, roles):
        if isinstance(self.jobs, Exception):
            raise self.jobs
        return list(self.jobs)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("NTFY_TOPIC", "test-topic")
    companies = tmp_path / "companies.yaml"
    companies.write_text("companies:\n  - {name: Acme, provider: fake, careers_url: https://acme.example}\n"
                         "  - {name: Other, provider: fake2, careers_url: https://other.example}\n"
                         "  - {name: Quiet, provider: fake, careers_url: https://off.example, enabled: false}\n",
                         encoding="utf-8")
    fake, fake2 = Fake(jobs=[job(0)]), Fake(jobs=[job(100)])  # non-empty: no "0 jobs" alerts
    monkeypatch.setitem(PROVIDERS, "fake", fake)
    monkeypatch.setitem(PROVIDERS, "fake2", fake2)
    send = FakeSend()
    http, _ = mock_http({})

    def go(now=NOW, **kw):
        return runner.run(now=now, http=http, send=send, state_dir=tmp_path / "state",
                          report_path=tmp_path / "reports" / "near_misses.md",
                          companies_path=companies, **kw)

    state = lambda name: json.loads((tmp_path / "state" / f"{name}.json").read_text())  # noqa: E731
    return SimpleNamespace(go=go, fake=fake, fake2=fake2, send=send, state=state, tmp=tmp_path)


def titles(send):
    return [p["title"] for p in send.pushes]


def job_titles(send):
    return [t for t in titles(send) if not t.startswith("Watcher")]


def test_baseline_is_silent_and_creates_files(env):
    env.fake.jobs = [job(1)]
    env.go()
    assert env.send.pushes == []
    assert (env.tmp / "reports" / "near_misses.md").read_text().startswith("# Near-misses")
    assert env.state("seen")["Acme"]["jobs"]["fake:1"]["decision"] == "baseline"


def test_second_run_pushes_only_new_matches(env):
    env.fake.jobs = [job(1)]
    env.go()
    env.fake.jobs = [job(1), job(2), job(3, title="Product Designer"), job(4, location="Singapore")]
    env.go()
    assert titles(env.send) == ["Data Engineer - Acme"]
    p = env.send.pushes[0]
    assert (p["priority"], p["click"]) == (4, "https://acme.example/jobs/2")
    assert "rule: synonym (100)" in p["message"]
    jobs = env.state("seen")["Acme"]["jobs"]
    assert (jobs["fake:3"]["decision"], jobs["fake:4"]["decision"]) == ("reject", "dropped")
    env.go()
    assert len(env.send.pushes) == 1  # never pushed twice


def test_more_than_five_matches_grouped(env):
    env.go()
    env.fake.jobs = [job(n) for n in range(1, 7)]
    env.go()
    assert titles(env.send) == ["6 new matches - Acme"]


def test_failed_push_stays_unseen_and_retries(env):
    env.go()
    env.fake.jobs = [job(1)]
    env.send.ok = False
    env.go()
    assert "fake:1" not in env.state("seen")["Acme"]["jobs"]
    env.send.ok = True
    env.go()
    assert env.state("seen")["Acme"]["jobs"]["fake:1"]["decision"] == "accept"


def test_crash_after_push_keeps_the_pushed_job(env, monkeypatch):
    env.go()
    env.fake.jobs = [job(1)]
    monkeypatch.setattr(notify, "health_push", lambda *a: 1 / 0)
    env.fake2.jobs = FetchError("down")
    env.go()
    env.go()
    env.fake.jobs = [job(1), job(2)]
    with pytest.raises(ZeroDivisionError):
        env.go()  # 3rd failure: the broken health_push runs after job 2 was pushed
    assert env.state("seen")["Acme"]["jobs"]["fake:2"]["decision"] == "accept"
    assert job_titles(env.send) == ["Data Engineer - Acme"] * 2


def test_failing_company_does_not_stop_others(env):
    env.fake2.jobs = RuntimeError("bug")
    env.go()
    env.fake.jobs = [job(1)]
    env.go()
    assert titles(env.send) == ["Data Engineer - Acme"]


def test_third_failure_alerts_once_then_recovered(env):
    env.fake2.jobs = FetchError("HTTP 500")
    for _ in range(4):
        env.go()
    assert titles(env.send) == ["Watcher: Other failing"]
    assert env.send.pushes[0]["priority"] == 2 and "watcher-health" in env.send.pushes[0]["tags"]
    env.fake2.jobs = [job(9)]
    env.go()
    assert titles(env.send)[-1] == "Watcher: Other recovered"


def test_zero_jobs_alert_on_baseline_and_after_nonzero(env):
    env.fake.jobs = env.fake2.jobs = []
    env.go()  # both companies return 0 on their first fetch
    assert sorted(titles(env.send)) == ["Watcher: Acme returned 0 jobs", "Watcher: Other returned 0 jobs"]
    env.go()
    assert len(env.send.pushes) == 2  # not repeated


def test_failed_alert_push_is_retried(env):
    env.fake.jobs = env.fake2.jobs = []
    env.send.ok = lambda title: "returned 0 jobs" not in title or len(env.send.pushes) > 2
    env.go()
    assert env.state("health")["Acme"]["alerted"] is None
    env.go()
    assert env.state("health")["Acme"]["alerted"] == "zero"


def test_fingerprint_change_rebaselines(env, tmp_path):
    env.fake.jobs = [job(1)]
    env.go()
    path = env.tmp / "companies.yaml"
    path.write_text(path.read_text().replace("https://acme.example}", "https://acme.example/new}"))
    env.fake.jobs = [job(1), job(2)]
    env.go()
    assert not any("Data Engineer" in t for t in titles(env.send))


def test_digest_after_seven_days(env):
    env.fake.jobs = [job(1)]
    env.go()
    env.go(now=NOW + timedelta(days=7))
    digest = [p for p in env.send.pushes if p["title"] == "Watcher weekly digest"]
    assert len(digest) == 1 and "runs: 1" in digest[0]["message"]
    assert env.state("weekly")["runs"] == 1  # reset, then this run counted


def test_unknown_location_near_miss_when_details_fail(env):
    env.go()
    env.fake.jobs = [job(1, location="2 Locations", known=False)]
    env.fake.fetch_details = lambda j, http: (_ for _ in ()).throw(FetchError("detail 500"))
    env.go()
    assert env.state("seen")["Acme"]["jobs"]["fake:1"]["rule"] == "location-unknown"
    assert "location-unknown" in (env.tmp / "reports" / "near_misses.md").read_text()


def test_unknown_location_resolved_by_details(env):
    env.go()
    env.fake.jobs = [job(1, location="2 Locations", known=False), job(2, location="2 Locations", known=False)]
    env.fake.fetch_details = lambda j, http: Details(location="Singapore" if j.id == "fake:1" else "Pune, India")
    env.go()
    assert env.state("seen")["Acme"]["jobs"]["fake:1"]["decision"] == "dropped"
    [push] = [p for p in env.send.pushes if not p["title"].startswith("Watcher")]
    assert push["message"].startswith("location: Pune, India")


def test_dry_run_writes_nothing(env):
    env.fake.jobs = [job(1)]
    env.go(dry_run=True)
    assert not (env.tmp / "state").exists() and env.send.pushes == []


def test_company_option_runs_disabled_entry(env):
    env.go(only="Quiet")
    assert set(env.state("seen")) == {"Quiet"}


def test_missing_topic_fails(env, monkeypatch):
    monkeypatch.delenv("NTFY_TOPIC")
    with pytest.raises(Exception, match="NTFY_TOPIC"):
        env.go()


def test_closed_stamped_when_a_job_disappears_and_cleared_when_back(env):
    env.fake.jobs = [job(1), job(2)]
    env.go()
    env.fake.jobs = [job(1)]
    env.go(now=NOW + timedelta(days=3))
    jobs = env.state("seen")["Acme"]["jobs"]
    assert jobs["fake:2"]["closed"] == "2026-12-01" and "closed" not in jobs["fake:1"]
    env.fake.jobs = [job(1), job(2)]
    env.go(now=NOW + timedelta(days=4))
    assert "closed" not in env.state("seen")["Acme"]["jobs"]["fake:2"]


def test_trends_report():
    from datetime import date
    from watcher import trends
    rec = lambda d, dec, title="Data Engineer", loc="Bangalore, India", **kw: {  # noqa: E731
        "first_seen": d + "T06:00+00:00", "title": title, "url": "u", "location": loc, "decision": dec, **kw}
    seen = {"Acme": {"jobs": {
        "a": rec("2026-12-01", "accept", closed="2026-12-05"),
        "b": rec("2026-12-02", "reject", title="Designer", loc="Pune"),
        "c": rec("2026-11-01", "baseline"),       # baseline: not counted as new
        "d": rec("2026-12-02", "dropped", loc="Singapore")}}}
    out = trends.build(seen, ["india", "bengaluru", "bangalore", "pune"], date(2026, 12, 6))
    assert "| 2026-11-30 | 2 | 1 |" in out          # week of Monday 30 Nov: 2 India jobs, 1 data role
    assert "| Acme | 2 | 1 | 2 | 4 |" in out        # open now: b and c (d is outside India); a was open 4 days
    assert "| bengaluru | 1 |" in out and "| pune | 1 |" in out
    assert "| Data Engineer | 1 |" in out
