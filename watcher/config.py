from dataclasses import dataclass
from pathlib import Path

import yaml

from .match import normalize_phrase, normalize_text
from .models import Company


class ConfigError(Exception):
    pass


@dataclass
class Roles:
    abbreviations: dict
    level_tokens: set
    synonyms: list
    exclude: list
    threshold: int
    review_threshold: int
    allow_extra_words: set
    generic_titles: list
    stack_keywords: list
    generic_min_keywords: int
    exclude_override_min_keywords: int
    locations: list
    workday_search_terms: list
    requirement_headings: list
    search_country: str | None


LIST_KEYS = ("level_tokens", "synonyms", "exclude", "generic_titles", "stack_keywords",
             "locations", "workday_search_terms")


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError) as e:
        raise ConfigError(f"{path}: {e}") from e


def _strings(path, key, value):
    if not isinstance(value, list) or not all(isinstance(v, (str, int)) for v in value):
        raise ConfigError(f"{path}: '{key}' must be a list of strings")
    return [str(v) for v in value]


def _int(path, key, value, lo, hi):
    if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi:
        raise ConfigError(f"{path}: '{key}' must be an integer between {lo} and {hi}")
    return value


def load_profile(config_path) -> dict:
    """config/profile.yaml, made by the setup page (web/): optional 'companies' and 'roles' lists."""
    path = Path(config_path).with_name("profile.yaml")
    if not path.exists():
        return {}
    raw = _load(path)
    return {k: _strings(path, k, raw[k]) for k in ("companies", "roles") if raw.get(k)}


def load_roles(path="config/roles.yaml") -> Roles:
    raw = _load(path)
    if roles := load_profile(path).get("roles"):  # the user's roles replace the synonyms
        raw["synonyms"] = roles
        # an exclude phrase inside a chosen role ("data analyst") would reject that role
        raw["exclude"] = [e for e in raw.get("exclude", [])
                          if not any(f" {e.lower()} " in f" {r.lower()} " for r in roles)]
    missing = [k for k in (*LIST_KEYS, "abbreviations", "fuzzy", "generic_min_keywords",
                           "exclude_override_min_keywords") if k not in raw]
    if missing:
        raise ConfigError(f"{path}: missing key(s) {', '.join(missing)}")
    if not isinstance(raw["abbreviations"], dict):
        raise ConfigError(f"{path}: 'abbreviations' must be a mapping")
    if not isinstance(raw["fuzzy"], dict):
        raise ConfigError(f"{path}: 'fuzzy' must be a mapping")
    abbr = {normalize_text(str(k)): normalize_text(str(v)) for k, v in raw["abbreviations"].items()}
    lists = {k: _strings(path, k, raw[k]) for k in LIST_KEYS}
    fuzzy = raw["fuzzy"]
    threshold = _int(path, "fuzzy.threshold", fuzzy.get("threshold"), 0, 100)
    review = _int(path, "fuzzy.review_threshold", fuzzy.get("review_threshold"), 0, threshold)
    phrase = lambda xs: [normalize_phrase(x, abbr) for x in xs]  # noqa: E731
    return Roles(
        abbreviations=abbr,
        level_tokens={normalize_text(t) for t in lists["level_tokens"]},
        synonyms=phrase(lists["synonyms"]),
        exclude=phrase(lists["exclude"]),
        threshold=threshold,
        review_threshold=review,
        allow_extra_words=set(phrase(_strings(path, "fuzzy.allow_extra_words",
                                              fuzzy.get("allow_extra_words", [])))),
        generic_titles=phrase(lists["generic_titles"]),
        stack_keywords=phrase(lists["stack_keywords"]),
        generic_min_keywords=_int(path, "generic_min_keywords", raw["generic_min_keywords"], 1, 1000),
        exclude_override_min_keywords=_int(path, "exclude_override_min_keywords",
                                           raw["exclude_override_min_keywords"], 1, 1000),
        locations=[normalize_text(x) for x in lists["locations"]],
        workday_search_terms=lists["workday_search_terms"],
        requirement_headings=[h.lower().replace("’", "'") for h in _strings(
            path, "requirement_headings", raw.get("requirement_headings", ["requirements:", "qualifications:"]))],
        search_country=str(raw["search_country"]).strip() if raw.get("search_country") else None,
    )


def load_companies(path="config/companies.yaml", providers=None) -> list[Company]:
    if providers is None:
        from .providers import PROVIDERS as providers
    raw = _load(path)
    entries = raw.get("companies")
    if not isinstance(entries, list):
        raise ConfigError(f"{path}: 'companies' must be a list")
    seen, out = set(), []
    for i, e in enumerate(entries):
        where = f"{path}: entry {i + 1}"
        if not isinstance(e, dict) or not e.get("name"):
            raise ConfigError(f"{where}: 'name' is required")
        name = str(e["name"])
        where = f"{path}: {name}"
        if name.casefold() in seen:
            raise ConfigError(f"{where}: duplicate name")
        seen.add(name.casefold())
        enabled = e.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ConfigError(f"{where}: 'enabled' must be true or false")
        selectors = e.get("selectors") or {}
        if not isinstance(selectors, dict):
            raise ConfigError(f"{where}: 'selectors' must be a mapping")
        provider = e.get("provider")
        if enabled and not provider and e.get("careers_url"):
            provider = detect_provider(str(e["careers_url"]), providers)
            if not provider:
                raise ConfigError(f"{where}: 'provider' missing and not recognisable from careers_url; "
                                  f"run check-company on it and copy the provider it prints")
        if enabled:
            if provider not in providers:
                raise ConfigError(f"{where}: 'provider' must be one of {', '.join(sorted(providers))}")
            if not str(e.get("careers_url", "")).startswith("https://"):
                raise ConfigError(f"{where}: 'careers_url' must start with https://")
            if provider == "sitemap" and not selectors.get("url_pattern"):
                raise ConfigError(f"{where}: sitemap needs 'selectors.url_pattern'")
        out.append(Company(name=name, provider=provider, careers_url=e.get("careers_url"),
                           front_end=e.get("front_end"), enabled=enabled, selectors=selectors))
    if wanted := load_profile(path).get("companies"):  # watch only the user's companies
        unknown = {w.casefold() for w in wanted} - {c.name.casefold() for c in out}
        if unknown:
            raise ConfigError(f"profile.yaml: unknown companies {', '.join(sorted(unknown))}")
        keep = {w.casefold() for w in wanted}
        for c in out:
            c.enabled = c.enabled and c.name.casefold() in keep
    return out


def detect_provider(careers_url: str, providers) -> str | None:
    """Provider for a job-board URL (Greenhouse, Lever, Ashby, Workday, Jibe ...), from its shape.
    Official career sites (phenom, sitemap, jsonld, playwright) cannot be told from the URL."""
    from .discover import candidates  # discover imports this module
    return next((p for p, _ in candidates(careers_url) if p in providers), None)


def fingerprint(company: Company, roles: Roles) -> str:
    fp = f"{company.provider}|{company.careers_url}"
    if company.provider == "workday":
        fp += "|" + ",".join(roles.workday_search_terms)
    return fp
