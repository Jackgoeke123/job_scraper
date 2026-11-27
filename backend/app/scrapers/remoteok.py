"""RemoteOK public feed.

Per RemoteOK's API terms we link back to the original posting on remoteok.com
for every job we surface; the frontend renders that link on each card.
"""
from __future__ import annotations

from .base import Job, classify_employment, strip_html, to_iso

API = "https://remoteok.com/api"


def _salary(raw, key: str) -> int | None:
    try:
        value = int(raw.get(key) or 0)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


async def fetch(client, token: str = "", ctx=None) -> list[Job]:
    resp = await client.get(API, headers={"Accept": "application/json"})
    resp.raise_for_status()
    payload = resp.json()

    jobs = []
    for raw in payload:
        # The first element is a legal/attribution notice, not a posting.
        if not isinstance(raw, dict) or not raw.get("id") or not raw.get("position"):
            continue

        title = str(raw["position"]).strip()
        url = raw.get("url") or raw.get("apply_url") or ""
        if not url:
            continue
        if url.startswith("/"):
            url = f"https://remoteok.com{url}"

        description = strip_html(raw.get("description"))
        tags = [str(t) for t in (raw.get("tags") or []) if t]

        jobs.append(
            Job(
                id=f"remoteok:{raw['id']}",
                source="remoteok",
                company=(raw.get("company") or "Unknown").strip(),
                title=title,
                url=url,
                location=(raw.get("location") or "Remote").strip(),
                description=description,
                department=", ".join(tags[:3]),
                employment_type=classify_employment(title, description[:1500]),
                remote="remote",
                posted_at=to_iso(raw.get("date") or raw.get("epoch")),
                salary_min=_salary(raw, "salary_min"),
                salary_max=_salary(raw, "salary_max"),
                tags=tags,
            )
        )
    return jobs
