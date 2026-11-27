"""Ashby public job board API."""
from __future__ import annotations

from ..companies import display_name
from .base import Job, classify_employment, classify_remote, strip_html, to_iso

API = "https://api.ashbyhq.com/posting-api/job-board/{token}"

_EMPLOYMENT = {
    "fulltime": "full_time",
    "parttime": "part_time",
    "intern": "internship",
    "contract": "contract",
    "temporary": "contract",
}


async def fetch(client, token: str, ctx=None) -> list[Job]:
    resp = await client.get(API.format(token=token))
    resp.raise_for_status()

    jobs = []
    for raw in resp.json().get("jobs", []):
        if raw.get("isListed") is False:
            continue
        job_id = str(raw.get("id") or "")
        title = (raw.get("title") or "").strip()
        url = raw.get("jobUrl") or raw.get("applyUrl") or ""
        if not (job_id and title and url):
            continue

        location = (raw.get("location") or "").strip()
        description = raw.get("descriptionPlain") or strip_html(raw.get("descriptionHtml"))
        department = (raw.get("department") or raw.get("team") or "").strip()

        kind = (raw.get("employmentType") or "").strip().lower()
        employment = _EMPLOYMENT.get(kind) or classify_employment(kind, title, description[:1500])

        workplace = (raw.get("workplaceType") or "").strip().lower()
        if raw.get("isRemote") and workplace != "hybrid":
            remote = "remote"
        elif workplace in ("remote", "hybrid", "onsite"):
            remote = workplace
        else:
            remote = classify_remote(location, description)

        jobs.append(
            Job(
                id=f"ashby:{token}:{job_id}",
                source="ashby",
                company=display_name(token),
                title=title,
                url=url,
                location=location,
                description=description,
                department=department,
                employment_type=employment,
                remote=remote,
                posted_at=to_iso(raw.get("publishedAt")),
            )
        )
    return jobs
