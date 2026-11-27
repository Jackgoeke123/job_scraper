"""Shared plumbing for job board scrapers."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[ \t\r\f\v]+")
BLANKLINE_RE = re.compile(r"\n{3,}")

# Employment type detection. Order matters: the first match wins, so the
# narrower patterns (intern, co-op) are listed before the broad ones.
_TYPE_PATTERNS = [
    ("internship", r"\b(intern|internship|co-?op|apprentice|placement student)\b"),
    ("part_time", r"\bpart[- ]time\b"),
    ("contract", r"\b(contract|contractor|freelance|temporary|fixed[- ]term)\b"),
    ("full_time", r"\bfull[- ]time\b"),
]

_REMOTE_RE = re.compile(r"\b(remote|work from home|distributed|anywhere)\b", re.I)
_HYBRID_RE = re.compile(r"\bhybrid\b", re.I)

# Check title signals in seniority order so "Senior Director" is executive.
_LEVEL_TITLE = [
    ("executive", r"\b(chief|c[te]o|cio|ciso|cfo|coo|president|vice[- ]president|\bvp\b|"
                  r"head of|director|partner|general manager)\b"),
    ("senior", r"\b(senior|sr|principal|lead|distinguished|fellow|iii|iv)\b|"
               r"^staff\s+(?!accountant\b)|\bengineering manager\b"),
    ("entry", r"\b(junior|jr|entry[- ]level|new[- ]?grad(uate)?|graduate|early[- ]career|"
              r"intern(ship)?|co-?op|apprentice|trainee|rotational)\b|\sI\b"),
    ("mid", r"\b(mid[- ]level|intermediate|ii)\b"),
]
_LEVEL_TITLE_RES = [(label, re.compile(pattern, re.I)) for label, pattern in _LEVEL_TITLE]
_ENTRY_TITLE_FALLBACK = re.compile(r"\b(associate|assistant)\b(?!\s+manager)", re.I)

# Require the years to refer to experience instead of company age or benefits.
_YEARS_RE = re.compile(
    r"\b(\d{1,2})(?:\s*(?:[-–—]|to)\s*\d{1,2})?(?:\s*\+)?\s+years?\b['’]?"
    r"\s+(?:of\s+)?(?:[\w/+.-]+\s+){0,5}experience\b",
    re.I,
)
_ENTRY_DESCRIPTION_RE = re.compile(
    r"\b(?:no\s+(?:(?:prior|professional|work)\s+)*experience\s+(?:is\s+)?required|"
    r"entry[- ]level\s+(?:role|position|opportunity))\b",
    re.I,
)


def strip_html(raw: str | None) -> str:
    """Turn a job board's HTML description into readable plain text."""
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<(br|/p|/li|/div|/h[1-6])[^>]*>", "\n", text, flags=re.I)
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = WS_RE.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    return BLANKLINE_RE.sub("\n\n", text).strip()


def classify_employment(*sources: str | None) -> str:
    """Infer full_time / internship / contract / part_time from any text."""
    blob = " ".join(s for s in sources if s).lower()
    for label, pattern in _TYPE_PATTERNS:
        if re.search(pattern, blob):
            return label
    return "full_time"


def classify_remote(location: str | None, description: str | None = None) -> str:
    """Return 'remote', 'hybrid', or 'onsite'."""
    loc = (location or "").strip()
    if loc:
        if _HYBRID_RE.search(loc):
            return "hybrid"
        return "remote" if _REMOTE_RE.search(loc) else "onsite"
    head = (description or "")[:600]
    if _HYBRID_RE.search(head):
        return "hybrid"
    return "remote" if _REMOTE_RE.search(head) else "onsite"


def classify_experience(title: str | None, description: str | None = None) -> str:
    """Infer an experience level from the title or stated requirements."""
    name = title or ""
    for label, pattern in _LEVEL_TITLE_RES:
        if pattern.search(name):
            return label

    body = description or ""
    if _ENTRY_DESCRIPTION_RE.search(body):
        return "entry"
    years = min((int(match[1]) for match in _YEARS_RE.finditer(body)), default=None)
    if years is None:
        return "entry" if _ENTRY_TITLE_FALLBACK.search(name) else "unknown"
    if years <= 2:
        return "entry"
    if years <= 4:
        return "mid"
    return "senior"


def to_iso(value) -> str | None:
    """Normalize the many timestamp shapes these APIs return to ISO-8601."""
    if value in (None, "", 0):
        return None
    try:
        if isinstance(value, (int, float)):
            # Lever and RemoteOK use epoch milliseconds / seconds.
            seconds = value / 1000 if value > 1e11 else value
            return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()
        text = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except (ValueError, OSError, OverflowError):
        return None


@dataclass
class ScrapeContext:
    """What a scraper may reuse from previous runs.

    Boards that need a second request per posting to get its description use
    this to skip postings already stored, so only genuinely new listings cost
    extra requests.
    """

    described_ids: frozenset = frozenset()


@dataclass
class Job:
    """One normalized posting, independent of which board it came from."""

    id: str
    source: str
    company: str
    title: str
    url: str
    location: str = ""
    description: str = ""
    employment_type: str = "full_time"
    experience: str | None = None  # Board-supplied level, when available.
    remote: str = "onsite"
    department: str = ""
    posted_at: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    tags: list[str] = field(default_factory=list)

    def search_text(self) -> str:
        return " ".join([self.title, self.department, " ".join(self.tags), self.description])
