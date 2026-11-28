import json
import logging

from tests.conftest import mock_http
from watcher import notify
from watcher.models import Company, Decision, Job


def test_send_posts_json_and_hides_topic(caplog):
    http, calls = mock_http({("POST", "https://ntfy.sh/"): [500, 500, 500, 500]})
    with caplog.at_level(logging.INFO, logger="watcher"):
        assert notify.send(http, "secret-topic", "T", "M", click="https://x", priority=4) is False
    body = json.loads(calls[0][2])
    assert body == {"topic": "secret-topic", "title": "T", "message": "M", "priority": 4, "tags": [],
                    "click": "https://x"}
    assert "secret-topic" not in caplog.text


def test_job_push_fields():
    j = Job(id="x:1", company="Acme", title="Data Engineer", location="Pune", url="https://a/1")
    p = notify.job_push(j, Decision("accept", "synonym", 100, "data engineer"))
    assert p["title"] == "Data Engineer - Acme" and p["click"] == "https://a/1" and p["priority"] == 4
    assert "first seen" in p["message"] and "rule: synonym (100)" in p["message"]


def test_group_push_caps_lines():
    jobs = [Job(id=f"x:{n}", company="Acme", title=f"DE {n}", location="Pune", url="u") for n in range(25)]
    p = notify.group_push(Company("Acme", careers_url="https://acme"), jobs)
    lines = p["message"].splitlines()
    assert len(lines) == 21 and lines[-1] == "...and 5 more" and p["click"] == "https://acme"


def test_health_and_digest_priorities():
    assert notify.health_push({"company": "A", "state": "failing", "detail": "x"})["priority"] == 2
    assert "runs: 3" in notify.digest_push({"runs": 3})["message"]


def test_job_push_shows_location_skills_and_requirements():
    from watcher.config import load_roles
    desc = ("About the team. We move data. Qualifications: 5+ years building pipelines with Spark "
            "and Airflow; strong SQL; Kafka is a plus.")
    j = Job(id="x:1", company="Acme", title="Data Engineer", location="Pune, India", url="u", description=desc)
    push = notify.job_push(j, Decision("accept", "synonym", 100, "data engineer"), load_roles())
    lines = push["message"].splitlines()
    assert lines[0] == "location: Pune, India"
    assert lines[2] == "skills: spark, airflow, kafka"
    assert lines[3].startswith("requirements: 5+ years building pipelines with Spark")
    assert lines[-1] == "rule: synonym (100)"


def test_requirements_excerpt_is_cut_at_a_word():
    text = "Requirements: " + "pipeline " * 60
    out = notify.requirements_excerpt(text, ["requirements:"])
    assert out.endswith("...") and len(out) <= notify.EXCERPT + 3
    assert notify.requirements_excerpt("No heading here.", ["requirements:"]) is None
    # A bare word in a sentence is not a heading; a configured heading is.
    text = "Understand business requirements. All About You - Strong SQL and Spark."
    assert notify.requirements_excerpt(text, ["requirements:", "all about you"]) == "Strong SQL and Spark."
