"""Remotive's public remote-jobs feed, with links back to its postings."""
from __future__ import annotations

from time import monotonic
from urllib.parse import urlsplit

from .base import Job, classify_employment, strip_html, to_iso

API = "https://remotive.com/api/remote-jobs"
CACHE_SECONDS = 6 * 60 * 60
_cached_feed: tuple[float, list[Job]] | None = None


async def fetch(client, token: str, ctx=None) -> list[Job]:
    global _cached_feed
    if _cached_feed and monotonic() - _cached_feed[0] < CACHE_SECONDS:
        return _cached_feed[1]

    response = await client.get(API)
    response.raise_for_status()
    postings = response.json()["jobs"]
    if not isinstance(postings, list):
        raise ValueError("Remotive feed did not return a jobs list")

    jobs = []
    for raw in postings:
        title = (raw.get("title") or "").strip()
        url = raw.get("url") or ""
        if not (raw.get("id") and title and urlsplit(url).hostname == "remotive.com"
                and url.startswith("https://")):
            continue

        description = strip_html(raw.get("description"))
        kind = (raw.get("job_type") or "").replace("_", " ")
        location = (raw.get("candidate_required_location") or "").strip()
        jobs.append(Job(
            id=f"remotive:{raw['id']}",
            source="remotive",
            company=(raw.get("company_name") or "Unknown").strip(),
            title=title,
            url=url,
            location=f"Remote · {location}" if location else "Remote",
            description=description,
            department=(raw.get("category") or "").strip(),
            employment_type=classify_employment(kind or title, description[:1500] if not kind else ""),
            remote="remote",
            posted_at=to_iso(raw.get("publication_date")),
            tags=raw.get("tags") or [],
        ))

    _cached_feed = monotonic(), jobs
    return jobs
