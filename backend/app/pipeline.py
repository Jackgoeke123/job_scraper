"""Scrape -> store -> score orchestration."""
from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter

import httpx

from . import db
from .config import DEFAULT_RESUME, MAX_CONCURRENCY, REQUEST_TIMEOUT, USER_AGENT
from .matching import Matcher, Profile, build_profile, find_skills, prepare, tokenize
from .resume import extract_text
from .scrapers import tasks
from .scrapers.base import ScrapeContext

# Characters of each description fed to the matcher.
SCORE_TEXT_LIMIT = 8000

# Postings sampled to estimate document frequencies. IDF is a corpus-wide
# statistic, so a few thousand documents give the same values as all of them
# while keeping memory flat no matter how many boards are configured.
IDF_SAMPLE = 6000

# Sampled postings retained to calibrate the signal bands.
CALIBRATION_SAMPLE = 1500

# Rows scored and written per batch.
SCORE_BATCH = 1000

log = logging.getLogger("job_scraper")

# Mutable snapshot of the in-flight (or last) refresh, served by /api/status.
STATE: dict = {"running": False, "phase": "idle", "boards_done": 0, "boards_total": 0,
               "scored_done": 0, "scored_total": 0,
               "last_run": None, "last_error": None, "report": None}


def load_profile() -> Profile:
    """Build the match profile from the configured resume."""
    path = db.get_meta("resume_path") or str(DEFAULT_RESUME)
    text = extract_text(path)
    profile = build_profile(text, source_path=str(path))
    db.set_meta("resume_path", str(path))
    db.set_meta("profile", profile.to_dict())
    return profile


async def _fetch_board(client, sem, source, token, fn, ctx, errors):
    async with sem:
        label = f"{source}:{token}" if token else source
        try:
            jobs = await fn(client, token, ctx)
            log.info("fetched %-24s %4d jobs", label, len(jobs))
            return jobs
        except httpx.HTTPStatusError as exc:
            errors.append({"board": label, "error": f"HTTP {exc.response.status_code}"})
        except Exception as exc:  # a dead board must not abort the whole run
            errors.append({"board": label, "error": f"{type(exc).__name__}: {exc}"})
        finally:
            STATE["boards_done"] += 1
        return []


async def scrape_all() -> tuple[list, list[dict]]:
    """Fetch every registered board concurrently."""
    board_tasks = tasks()
    STATE.update(phase="scraping", boards_done=0, boards_total=len(board_tasks))

    errors: list[dict] = []
    ctx = ScrapeContext(described_ids=db.described_ids())
    sem = asyncio.Semaphore(MAX_CONCURRENCY)
    limits = httpx.Limits(max_connections=MAX_CONCURRENCY * 2)
    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT, follow_redirects=True, limits=limits,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    ) as client:
        results = await asyncio.gather(
            *(_fetch_board(client, sem, s, t, fn, ctx, errors) for s, t, fn in board_tasks)
        )

    # Boards occasionally repeat a posting; last write wins.
    merged = {job.id: job for batch in results for job in batch}
    return list(merged.values()), errors


def _doc_text(row) -> str:
    """Postings front-load the real requirements; the tail is boilerplate
    (EEO notices, benefits). Capping keeps scoring fast and cuts noise."""
    return " ".join([
        row["title"],
        row["department"] or "",
        (row["description"] or "")[:SCORE_TEXT_LIMIT],
    ])


def rescore() -> int:
    """Rebuild the profile and re-score every stored posting.

    Streams the corpus in two passes so peak memory stays flat: one sampled
    pass to learn document frequencies, one to score and persist in batches.
    """
    STATE["phase"] = "scoring"
    profile = load_profile()

    with db.connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()["n"]
        STATE.update(scored_done=0, scored_total=total)

        sample = conn.execute(
            "SELECT title, department, description FROM jobs LIMIT ?", (IDF_SAMPLE,)
        )
        doc_freq: Counter = Counter()
        retained: list[tuple[Counter, set]] = []
        for row in sample:
            text = _doc_text(row)
            counts = Counter(tokenize(text))
            doc_freq.update(counts.keys())
            # A bounded slice is kept to calibrate the signal bands once the
            # IDF table exists; the rest is discarded as we go.
            if len(retained) < CALIBRATION_SAMPLE:
                retained.append((counts, find_skills(text)))

        matcher = Matcher(profile, doc_freq, min(total, IDF_SAMPLE))
        log.info("signal bands: %s", matcher.calibrate(retained))
        retained.clear()

        cursor = conn.execute("SELECT id, title, department, description FROM jobs")
        done = 0
        while rows := cursor.fetchmany(SCORE_BATCH):
            batch = {}
            for row in rows:
                doc = prepare(row["id"], row["title"], _doc_text(row))
                batch[doc.id] = matcher.score(doc)
            db.apply_scores(batch)
            done += len(rows)
            STATE["scored_done"] = done

    return done


async def refresh(prune_stale: bool = True) -> dict:
    """Full cycle: scrape every board, store, score, drop vanished postings."""
    if STATE["running"]:
        return {"skipped": "a refresh is already running"}

    STATE.update(running=True, phase="starting", last_error=None)
    started = time.time()
    cutoff = db.now()
    try:
        jobs, errors = await scrape_all()
        new, updated = db.upsert_jobs(jobs)

        # Keep the last results from failed boards. Skip pruning entirely
        # when widespread failures make the refresh unreliable.
        removed = 0
        if prune_stale and len(errors) < STATE["boards_total"] / 2:
            removed = db.prune(cutoff, [error["board"] for error in errors])

        scored = await asyncio.to_thread(rescore)

        report = {
            "fetched": len(jobs), "new": new, "updated": updated,
            "removed": removed, "scored": scored, "errors": errors,
            "boards": STATE["boards_total"],
            "seconds": round(time.time() - started, 1),
            "finished_at": db.now(),
        }
        db.set_meta("last_report", report)
        STATE.update(last_run=report["finished_at"], report=report)
        return report
    except Exception as exc:
        log.exception("refresh failed")
        STATE["last_error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        STATE.update(running=False, phase="idle")
