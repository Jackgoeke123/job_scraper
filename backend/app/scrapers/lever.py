"""Lever public postings API."""
from __future__ import annotations

from ..companies import display_name
from .base import Job, classify_employment, classify_remote, strip_html, to_iso

API = "https://api.lever.co/v0/postings/{token}?mode=json"

_COMMITMENT = {
    "full-time": "full_time",
    "part-time": "part_time",
    "intern": "internship",
    "internship": "internship",
    "contract": "contract",
    "temporary": "contract",
}


async def fetch(client, token: str, ctx=None) -> list[Job]:
    resp = await client.get(API.format(token=token))
    resp.raise_for_status()

    jobs = []
    for raw in resp.json():
        job_id = str(raw.get("id") or "")
        title = (raw.get("text") or "").strip()
        url = raw.get("hostedUrl") or raw.get("applyUrl") or ""
        if not (job_id and title and url):
            continue

        categories = raw.get("categories") or {}
        location = (categories.get("location") or "").strip()
        team = (categories.get("team") or "").strip()
        body = raw.get("descriptionPlain") or "\n\n".join(
            part for part in (raw.get("openingPlain"), raw.get("descriptionBodyPlain")) if part
        )
        sections = [body]
        for section in raw.get("lists") or []:
            sections.extend((section.get("text"), strip_html(section.get("content"))))
        sections.append(raw.get("additionalPlain"))
        description = "\n\n".join(part for part in sections if part).replace("\xa0", " ")

        commitment = (categories.get("commitment") or "").strip().lower()
        employment = _COMMITMENT.get(commitment) or classify_employment(commitment, title, description[:1500])

        workplace = (raw.get("workplaceType") or "").strip().lower()
        remote = workplace if workplace in ("remote", "hybrid", "onsite") else classify_remote(location, description)

        jobs.append(
            Job(
                id=f"lever:{token}:{job_id}",
                source="lever",
                company=display_name(token),
                title=title,
                url=url,
                location=location,
                description=description,
                department=team,
                employment_type=employment,
                remote=remote,
                posted_at=to_iso(raw.get("createdAt")),
            )
        )
    return jobs
