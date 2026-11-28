import html
import re

from rapidfuzz import fuzz

from .models import Decision


def normalize_text(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s]|_", " ", s.lower()).split())


def normalize_phrase(s: str, abbreviations: dict) -> str:
    return " ".join(abbreviations.get(w, w) for w in normalize_text(s).split())


def normalize_title(title: str, roles) -> str:
    text = re.sub(r"\bsde (\d)\b", r"sde\1", normalize_text(title))
    words = (roles.abbreviations.get(w, w) for w in text.split())
    return " ".join(w for w in words if w not in roles.level_tokens)


def has_phrase(text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {text} "  # both sides are normalized, space-separated


def strip_html(s: str) -> str:
    # Unescape twice: Greenhouse sends HTML-escaped HTML, so entities survive one pass.
    return html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s)))


def stack_found(description: str | None, roles) -> list[str]:
    if not description:
        return []
    text = normalize_text(strip_html(description))
    return [k for k in roles.stack_keywords if has_phrase(text, k)]


def stack_count(description: str | None, roles) -> int:
    return len(stack_found(description, roles))


def location_ok(location: str, roles) -> bool:
    text = normalize_text(location)
    return any(has_phrase(text, loc) for loc in roles.locations)


def match(title: str, get_description, roles) -> Decision:
    norm = normalize_title(title, roles)
    words = set(norm.split())
    cache = []

    def description():
        if not cache:
            cache.append(get_description())
        return cache[0]

    if any(has_phrase(norm, x) for x in roles.exclude):
        if any(has_phrase(norm, s) for s in roles.synonyms):
            return Decision("near_miss", "exclude+synonym", 100, norm)
        n = stack_count(description(), roles)
        if n >= roles.exclude_override_min_keywords:
            return Decision("near_miss", "exclude-override", n, norm)
        return Decision("reject", "exclude", 0, norm)

    if any(has_phrase(norm, s) for s in roles.synonyms):
        return Decision("accept", "synonym", 100, norm)

    # Equal word sets always score 100, so checking every synonym is the fuzzy accept.
    if any(set(s.split()) == words - roles.allow_extra_words for s in roles.synonyms):
        return Decision("accept", "fuzzy", 100, norm)
    best = round(max((fuzz.token_set_ratio(norm, s) for s in roles.synonyms), default=0))

    if any(words == set(g.split()) for g in roles.generic_titles):
        n = stack_count(description(), roles)
        if n >= roles.generic_min_keywords:
            return Decision("accept", "generic+stack", n, norm)

    if best >= roles.review_threshold:
        return Decision("near_miss", "fuzzy", best, norm)
    return Decision("reject", "none", 0, norm)
