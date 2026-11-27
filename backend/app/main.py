"""FastAPI application exposing the scraped, scored job corpus."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, pipeline
from .config import BASE_DIR
from .scrapers import SOURCES

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("job_scraper")

FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    try:
        pipeline.load_profile()
        log.info("profile loaded from %s", db.get_meta("resume_path"))
    except Exception as exc:
        log.warning("no usable resume yet (%s); set one via POST /api/profile", exc)
    yield


app = FastAPI(title="Job Scraper", version="1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------- jobs

@app.get("/api/jobs")
def list_jobs(
    q: str = "",
    location: str = "",
    company: list[str] = Query(default=[]),
    source: list[str] = Query(default=[]),
    remote: list[str] = Query(default=[]),
    employment_type: list[str] = Query(default=[]),
    experience: list[str] = Query(default=[]),
    skills: list[str] = Query(default=[]),
    min_score: float | None = None,
    posted_within_days: int | None = None,
    status: str | None = None,
    sort: str = "score",
    limit: int = 50,
    offset: int = 0,
):
    """Search across all job types by default and rank by resume match score."""
    return db.query_jobs({
        "q": q, "location": location, "company": company, "source": source,
        "remote": remote, "employment_type": employment_type,
        "experience": experience, "skills": skills,
        "min_score": min_score, "posted_within_days": posted_within_days,
        "status": status, "sort": sort, "limit": limit, "offset": offset,
    })


@app.get("/api/jobs/{job_id:path}")
def job_detail(job_id: str):
    job = db.get_job(job_id)
    if job is None:
        raise HTTPException(404, "No such job")
    return job


class StatusUpdate(BaseModel):
    status: str | None = None  # saved | applied | hidden | null to clear


@app.post("/api/jobs/{job_id:path}/status")
def update_status(job_id: str, payload: StatusUpdate):
    if payload.status not in (None, "saved", "applied", "hidden"):
        raise HTTPException(400, "status must be saved, applied, hidden, or null")
    if db.get_job(job_id) is None:
        raise HTTPException(404, "No such job")
    db.set_status(job_id, payload.status)
    return {"job_id": job_id, "status": payload.status}


# ---------------------------------------------------------------- metadata

@app.get("/api/facets")
def facets():
    data = db.facets()
    data["all_sources"] = SOURCES
    profile = db.get_meta("profile") or {}
    data["profile_skills"] = profile.get("skills", [])
    data["profile_families"] = profile.get("families", [])
    return data


@app.get("/api/status")
def status():
    return {
        **pipeline.STATE,
        "last_report": pipeline.STATE.get("report") or db.get_meta("last_report"),
        "resume_path": db.get_meta("resume_path"),
        "job_count": db.facets()["total"],
    }


@app.get("/api/profile")
def get_profile():
    profile = db.get_meta("profile")
    if not profile:
        raise HTTPException(404, "No resume loaded yet")
    return profile


class ResumeRequest(BaseModel):
    path: str


@app.post("/api/profile")
async def set_resume(payload: ResumeRequest):
    """Point the matcher at a different resume and re-score everything."""
    previous = db.get_meta("resume_path")
    db.set_meta("resume_path", payload.path)
    try:
        profile = pipeline.load_profile()
    except Exception as exc:
        db.set_meta("resume_path", previous)  # keep the working resume in place
        raise HTTPException(400, str(exc))
    await asyncio.to_thread(pipeline.rescore)
    return profile.to_dict()


@app.post("/api/refresh")
async def refresh(background: BackgroundTasks):
    if pipeline.STATE["running"]:
        return {"started": False, "reason": "a refresh is already running"}
    background.add_task(pipeline.refresh)
    return {"started": True}


@app.post("/api/rescore")
async def rescore():
    return {"scored": await asyncio.to_thread(pipeline.rescore)}


# ---------------------------------------------------------------- frontend

if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        """Serve the built SPA for any non-API route."""
        if full_path.startswith("api/"):
            raise HTTPException(404, "Unknown API route")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
