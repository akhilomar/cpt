"""reports/trends.md: hiring trends from state/seen.json (python -m watcher trends)."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from .match import normalize_text
from .state import load

INDIA = ("accept", "near_miss", "reject")  # judged jobs; "dropped" is outside India, "baseline" predates tracking
DATA = ("accept", "near_miss")
WEEKS = 12
SAME_CITY = {"bangalore": "bengaluru", "banglore": "bengaluru", "gurgaon": "gurugram"}


def _day(s: str) -> date:
    return date.fromisoformat(s[:10])


def build(seen: dict, locations, today: date) -> str:
    weekly = defaultdict(Counter)
    by_company = defaultdict(Counter)
    days_open = defaultdict(list)
    cities, titles = Counter(), Counter()
    start = today - timedelta(weeks=WEEKS)
    for company, entry in seen.items():
        for rec in entry.get("jobs", {}).values():
            first, dec = _day(rec["first_seen"]), rec.get("decision")
            closed = _day(rec["closed"]) if rec.get("closed") else None
            if dec != "dropped":
                by_company[company]["open"] += closed is None
            if dec not in INDIA:
                continue
            days_open[company] += [(closed - first).days] if closed else []
            if first >= start:
                week = first - timedelta(days=first.weekday())
                weekly[week]["new"] += 1
                weekly[week]["data"] += dec in DATA
            if first >= today - timedelta(days=90):
                by_company[company]["new90"] += 1
                by_company[company]["data90"] += dec in DATA
                loc = normalize_text(rec.get("location") or "")
                city = next((x for x in locations if x != "india" and x in loc), "india (city not given)" if loc else None)
                if city:
                    cities[SAME_CITY.get(city, city)] += 1
                if dec in DATA:
                    titles[" ".join(rec["title"].split())] += 1

    out = [f"# Hiring trends\n\nBuilt {today} from state/seen.json. Counts are India jobs first seen by the watcher;",
           "a company's first run is a silent baseline and is left out. Workday sites are read through",
           "roles.yaml workday_search_terms, so they count only jobs matching those words.\n",
           f"## New jobs per week (last {WEEKS} weeks)\n", "| week of | new jobs | data roles |", "|---|---|---|"]
    out += [f"| {w} | {c['new']} | {c['data']} |" for w, c in sorted(weekly.items())]
    out += ["\n## By company\n", "| company | new jobs, 90 days | data roles, 90 days | open now | median days open |",
            "|---|---|---|---|---|"]
    for company in sorted(by_company, key=lambda k: (-by_company[k]["new90"], k)):
        c, d = by_company[company], days_open[company]
        out.append(f"| {company} | {c['new90']} | {c['data90']} | {c['open']} | {median(d) if d else '-'} |")
    out += ["\n## Cities, new jobs in 90 days\n", "| city | jobs |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in cities.most_common(15)]
    out += ["\n## Data-role titles, 90 days\n", "| title | times |", "|---|---|"]
    out += [f"| {k.replace('|', '/')} | {v} |" for k, v in titles.most_common(20)]
    return "\n".join(out) + "\n"


def write(state_dir="state", report_path="reports/trends.md", roles_path="config/roles.yaml", today=None) -> None:
    from .config import load_roles
    text = build(load(Path(state_dir) / "seen.json"), load_roles(roles_path).locations,
                 today or datetime.now(timezone.utc).date())
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text(text, encoding="utf-8")
