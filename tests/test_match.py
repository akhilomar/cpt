import pytest

from watcher.config import load_roles
from watcher.match import location_ok, match

ROLES = load_roles("config/roles.yaml")
DE = "We build pipelines with Spark, Airflow, Kafka and Snowflake."
TWO = "Python services using Spark and Kafka."
THREE = "Spark, Kafka and dbt on Databricks."

# (title, description, decision, rule, score) - the trace table in the design, section 6.
CASES = [
    ("Data Entry Operator", None, "reject", "exclude", 0),
    ("ETL Developer", None, "accept", "synonym", 100),
    ("Analytics Engineer", None, "accept", "synonym", 100),
    ("Data Scientist", "Statistics and modelling.", "reject", "exclude", 0),
    ("Engineer II, Data Platform", None, "accept", "fuzzy", 100),
    ("Big Data Developer", None, "accept", "synonym", 100),
    ("Architect - Data Engineer", None, "accept", "synonym", 100),
    ("Associate Manager - Data Engineering", None, "accept", "synonym", 100),
    ("Deputy Director Data Engineering", None, "accept", "synonym", 100),
    ("Lead Engineer 2 - Enterprise Data Operations Analyst", None, "near_miss", "fuzzy", 100),
    ("Lead Engineer - Data Analyst", DE, "near_miss", "exclude-override", 4),
    ("Sr. Data Engg - Platform", None, "accept", "synonym", 100),
    ("Cloud Engineer", None, "near_miss", "fuzzy", 100),
    ("Data Architect", None, "near_miss", "fuzzy", 100),
    ("Analytics Manager", None, "near_miss", "fuzzy", 100),
    ("Data Engineer - Sales Analytics", None, "near_miss", "exclude+synonym", 100),
    ("Software Engineer", TWO, "near_miss", "fuzzy", 80),
    ("Software Engineer", THREE, "accept", "generic+stack", 4),
    ("Lead Engineer", TWO, "near_miss", "fuzzy", 100),
    ("Developer", None, "near_miss", "fuzzy", 100),
    ("Platform Engineer", THREE, "accept", "generic+stack", 4),
    ("Engineer - Platform", THREE, "accept", "generic+stack", 4),
]


@pytest.mark.parametrize("title,description,result,rule,score", CASES)
def test_trace_table(title, description, result, rule, score):
    d = match(title, lambda: description, ROLES)
    assert (d.result, d.rule, d.score) == (result, rule, score), d.normalized


def test_intern_does_not_hit_internal():
    assert match("Internal Tools Engineer", lambda: None, ROLES).rule != "exclude"


def test_config_phrases_go_through_abbreviations(tmp_path):
    text = open("config/roles.yaml", encoding="utf-8").read()
    path = tmp_path / "roles.yaml"
    path.write_text(text.replace("synonyms: [data engineer,", "synonyms: [data engineering,"),
                    encoding="utf-8")
    assert match("Data Engineer", lambda: None, load_roles(path)).rule == "synonym"


def test_description_fetched_at_most_once():
    calls = []
    match("Software Engineer", lambda: calls.append(1) or TWO, ROLES)
    match("Data Scientist", lambda: calls.append(1) or None, ROLES)
    assert len(calls) == 2


def test_location():
    assert location_ok("Bengaluru, Karnataka, India", ROLES)
    assert location_ok("Remote - India", ROLES)
    assert not location_ok("Singapore", ROLES)
