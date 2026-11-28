from datetime import date, datetime, timezone
from urllib.parse import urlsplit


def parse_date(value) -> date | None:
    """ISO date/datetime string, or epoch seconds/milliseconds."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and value > 0:
        seconds = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(seconds, timezone.utc).date()
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            return None
    return None


def origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def join(*parts) -> str:
    return "; ".join(dict.fromkeys(p.strip() for p in parts if p and p.strip()))
