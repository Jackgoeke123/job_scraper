"""SmartRecruiters public postings API.

Unlike the other providers, the listing endpoint carries no description and no
public URL, so each posting needs a second request. Postings already stored
with a description are skipped via the scrape context, which keeps repeat
refreshes to roughly one request per genuinely new listing.
"""
from __future__ import annotations

import asyncio

from ..companies import display_name
from .base import (
    Job,
    ScrapeContext,
    classify_employment,
    classify_remote,
    strip_html,
    to_iso,
)

LIST_API = "https://api.smartrecruiters.com/v1/companies/{token}/postings"
DETAIL_API = "https://api.smartrecruiters.com/v1/companies/{token}/postings/{job_id}"
PUBLIC_URL = "https://jobs.smartrecruiters.com/{company}/{job_id}"

PAGE_SIZE = 100
MAX_PAGES = 20
DETAIL_CONCURRENCY = 10

_EMPLOYMENT = {
    "permanent": "full_time",
    "full-time": "full_time",
    "part-time": "part_time",
    "intern": "internship",
    "internship": "internship",
    "temporary": "contract",
    "contractor": "contract",
    "contract": "contract",
}

# SmartRecruiters states a level per posting, which is better than inferring.
_EXPERIENCE = {
    "internship": "entry",
    "student_intern": "entry",
    "entry_level": "entry",
    "associate": "entry",
    "mid_senior_level": "mid",
    "professional": "mid",
    "experienced": "mid",
    "senior": "senior",
    "manager": "senior",
    "director": "executive",
    "executive": "executive",
}


async def _list_postings(client, token: str) -> list[dict]:
    """Page through the board; stop as soon as a page is short."""
    postings, offset = [], 0
    for _ in range(MAX_PAGES):
        resp = await client.get(
            LIST_API.format(token=token), params={"limit": PAGE_SIZE, "offset": offset}
        )
        resp.raise_for_status()
        page = resp.json().get("content", [])
        postings.extend(page)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    return postings


async def _description(client, sem, token: str, job_id: str) -> str:
    """Fetch and flatten one posting's job ad sections."""
    async with sem:
        try:
            resp = await client.get(DETAIL_API.format(token=token, job_id=job_id))
            if resp.status_code != 200:
                return ""
            sections = (resp.json().get("jobAd") or {}).get("sections") or {}
        except Exception:
            return ""

    parts = [
        (sections.get(name) or {}).get("text", "")
        for name in ("jobDescription", "qualifications", "additionalInformation")
    ]
    return strip_html("\n\n".join(p for p in parts if p))


async def fetch(client, token: str, ctx: ScrapeContext | None = None) -> list[Job]:
    known = ctx.described_ids if ctx else frozenset()
    postings = await _list_postings(client, token)

    # Only postings we have never described cost a detail request.
    wanted = [
        p for p in postings
        if p.get("id") and f"smartrecruiters:{token}:{p['id']}" not in known
    ]
    sem = asyncio.Semaphore(DETAIL_CONCURRENCY)
    descriptions = dict(
        zip(
            (p["id"] for p in wanted),
            await asyncio.gather(
                *(_description(client, sem, token, p["id"]) for p in wanted)
            ),
        )
    )

    jobs = []
    for raw in postings:
        job_id = str(raw.get("id") or "")
        title = (raw.get("name") or "").strip()
        if not (job_id and title):
            continue

        company = (raw.get("company") or {}).get("identifier") or display_name(token)
        location = (raw.get("location") or {}).get("fullLocation") or ""
        location = ", ".join(part.strip() for part in location.split(",") if part.strip())
        department = ((raw.get("department") or {}).get("label")
                      or (raw.get("function") or {}).get("label") or "")
        description = descriptions.get(job_id, "")

        kind = ((raw.get("typeOfEmployment") or {}).get("id") or "").lower()
        employment = _EMPLOYMENT.get(kind) or classify_employment(kind, title, description[:1500])

        level_id = ((raw.get("experienceLevel") or {}).get("id") or "").lower()
        experience = _EXPERIENCE.get(level_id)

        place = raw.get("location") or {}
        if place.get("hybrid"):
            remote = "hybrid"
        elif place.get("remote"):
            remote = "remote"
        else:
            remote = classify_remote(location, description)

        jobs.append(
            Job(
                id=f"smartrecruiters:{token}:{job_id}",
                source="smartrecruiters",
                company=(raw.get("company") or {}).get("name") or display_name(token),
                title=title,
                url=PUBLIC_URL.format(company=company, job_id=job_id),
                location=location,
                description=description,
                department=department,
                employment_type=employment,
                experience=experience,
                remote=remote,
                posted_at=to_iso(raw.get("releasedDate")),
            )
        )
    return jobs
