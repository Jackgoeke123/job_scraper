"""Greenhouse public board API."""
from __future__ import annotations

from ..companies import display_name
from .base import Job, classify_employment, classify_remote, strip_html, to_iso

API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"


async def fetch(client, token: str, ctx=None) -> list[Job]:
    resp = await client.get(API.format(token=token))
    resp.raise_for_status()
    payload = resp.json()

    jobs = []
    for raw in payload.get("jobs", []):
        job_id = str(raw.get("id") or "")
        title = (raw.get("title") or "").strip()
        url = raw.get("absolute_url") or ""
        if not (job_id and title and url):
            continue

        location = ((raw.get("location") or {}).get("name") or "").strip()
        description = strip_html(raw.get("content"))
        departments = [d.get("name", "") for d in (raw.get("departments") or [])]
        department = ", ".join(d for d in departments if d)

        jobs.append(
            Job(
                id=f"greenhouse:{token}:{job_id}",
                source="greenhouse",
                company=raw.get("company_name") or display_name(token),
                title=title,
                url=url,
                location=location,
                description=description,
                department=department,
                employment_type=classify_employment(title, department, description[:1500]),
                remote=classify_remote(location, description),
                posted_at=to_iso(raw.get("first_published") or raw.get("updated_at")),
            )
        )
    return jobs
