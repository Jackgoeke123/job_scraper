"""SQLite persistence for scraped postings."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from .config import DB_PATH
from .scrapers.base import classify_experience

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id              TEXT PRIMARY KEY,
    source          TEXT NOT NULL,
    company         TEXT NOT NULL,
    title           TEXT NOT NULL,
    url             TEXT NOT NULL,
    location        TEXT DEFAULT '',
    description     TEXT DEFAULT '',
    department      TEXT DEFAULT '',
    employment_type TEXT DEFAULT 'full_time',
    experience      TEXT DEFAULT 'unknown',
    remote          TEXT DEFAULT 'onsite',
    posted_at       TEXT,
    salary_min      INTEGER,
    salary_max      INTEGER,
    tags            TEXT DEFAULT '[]',
    score           REAL DEFAULT 0,
    matched_skills  TEXT DEFAULT '[]',
    score_detail    TEXT DEFAULT '{}',
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_score   ON jobs(score DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_posted  ON jobs(posted_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);

CREATE TABLE IF NOT EXISTS job_status (
    job_id     TEXT PRIMARY KEY,
    status     TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""

SORTS = {
    "score": "j.score DESC, j.posted_at DESC",
    "posted": "j.posted_at DESC NULLS LAST, j.score DESC",
    "company": "j.company ASC, j.score DESC",
    "title": "j.title ASC",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.execute("BEGIN IMMEDIATE")
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)")}
        if "score_detail" not in columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN score_detail TEXT DEFAULT '{}'")
        if "experience" not in columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN experience TEXT")

        if not conn.execute("SELECT 1 FROM meta WHERE key = 'experience_backfilled'").fetchone():
            conn.create_function("classify_experience", 2, classify_experience)
            conn.execute(
                "UPDATE jobs SET experience = classify_experience(title, description) "
                "WHERE experience IS NULL OR source != 'smartrecruiters'"
            )
            conn.execute("INSERT INTO meta(key, value) VALUES('experience_backfilled', 'true')")


def set_meta(key: str, value) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )


def get_meta(key: str, default=None):
    with connect() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    if row is None:
        return default
    try:
        return json.loads(row["value"])
    except (json.JSONDecodeError, TypeError):
        return default


def upsert_jobs(jobs) -> tuple[int, int]:
    """Insert or refresh postings. Returns (new, updated)."""
    stamp = now()
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = {r["id"] for r in conn.execute("SELECT id FROM jobs")}
        rows = []
        for j in jobs:
            description = j.description
            if not j.experience and not description and j.id in existing:
                description = conn.execute(
                    "SELECT description FROM jobs WHERE id = ?", (j.id,)
                ).fetchone()["description"]
            experience = j.experience or classify_experience(j.title, description)
            rows.append((
                j.id, j.source, j.company, j.title, j.url, j.location, j.description,
                j.department, j.employment_type, experience, j.remote, j.posted_at,
                j.salary_min, j.salary_max, json.dumps(j.tags), stamp, stamp,
            ))
        conn.executemany(
            """
            INSERT INTO jobs (id, source, company, title, url, location, description,
                              department, employment_type, experience, remote, posted_at,
                              salary_min, salary_max, tags, first_seen, last_seen)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, url=excluded.url, location=excluded.location,
                -- Boards that fetch descriptions separately skip ones already
                -- stored, so an empty incoming body must not erase a good one.
                description=CASE WHEN excluded.description != ''
                                 THEN excluded.description ELSE jobs.description END,
                department=excluded.department,
                employment_type=excluded.employment_type,
                experience=excluded.experience, remote=excluded.remote,
                posted_at=excluded.posted_at, salary_min=excluded.salary_min,
                salary_max=excluded.salary_max, tags=excluded.tags,
                last_seen=excluded.last_seen
            """,
            rows,
        )
    new = sum(1 for j in jobs if j.id not in existing)
    return new, len(jobs) - new


def apply_scores(scores: dict[str, tuple[float, list[str], dict]]) -> None:
    with connect() as conn:
        conn.executemany(
            "UPDATE jobs SET score=?, matched_skills=?, score_detail=? WHERE id=?",
            [
                (score, json.dumps(skills), json.dumps(detail), jid)
                for jid, (score, skills, detail) in scores.items()
            ],
        )


def prune(before: str, failed_boards: list[str]) -> int:
    """Drop unseen postings while retaining the last results of failed boards."""
    where = ["last_seen < ?"]
    for _ in failed_boards:
        where.append("instr(id, ?) != 1")
    with connect() as conn:
        cur = conn.execute(
            f"DELETE FROM jobs WHERE {' AND '.join(where)}",
            (before, *(f"{board}:" for board in failed_boards)),
        )
        return cur.rowcount


def _filters(params: dict) -> tuple[str, list]:
    where, args = ["1=1"], []

    if q := (params.get("q") or "").strip():
        # Every term must appear somewhere in the posting (AND semantics).
        for term in q.split():
            where.append("(j.title LIKE ? OR j.company LIKE ? OR j.description LIKE ?"
                         " OR j.department LIKE ?)")
            args += [f"%{term}%"] * 4

    if loc := (params.get("location") or "").strip():
        where.append("j.location LIKE ?")
        args.append(f"%{loc}%")

    for field in ("source", "company", "remote", "employment_type", "experience"):
        values = params.get(field) or []
        if values:
            where.append(f"j.{field} IN ({','.join('?' * len(values))})")
            args += values

    if (min_score := params.get("min_score")) is not None:
        where.append("j.score >= ?")
        args.append(float(min_score))

    if days := params.get("posted_within_days"):
        where.append("j.posted_at >= datetime('now', ?)")
        args.append(f"-{int(days)} days")

    if skills := params.get("skills") or []:
        for skill in skills:
            where.append("j.matched_skills LIKE ?")
            args.append(f'%"{skill}"%')

    status = params.get("status")
    if status == "hidden":
        where.append("s.status = 'hidden'")
    elif status in ("saved", "applied"):
        where.append("s.status = ?")
        args.append(status)
    else:
        where.append("(s.status IS NULL OR s.status != 'hidden')")

    return " AND ".join(where), args


def query_jobs(params: dict) -> dict:
    clause, where_args = _filters(params)
    sort = params.get("sort") or "score"
    order = SORTS.get(sort, SORTS["score"])
    limit = max(1, min(int(params.get("limit") or 50), 200))
    offset = max(0, int(params.get("offset") or 0))

    base = f"FROM jobs j LEFT JOIN job_status s ON s.job_id = j.id WHERE {clause}"
    with connect() as conn:
        conn.execute("BEGIN")
        total = conn.execute(f"SELECT COUNT(*) AS n {base}", where_args).fetchone()["n"]
        rows = conn.execute(
            f"SELECT j.*, s.status {base} ORDER BY {order}, j.id LIMIT ? OFFSET ?",
            where_args + [limit, offset],
        ).fetchall()

    return {"total": total, "limit": limit, "offset": offset,
            "jobs": [_row_to_job(r) for r in rows]}


def _row_to_job(row: sqlite3.Row) -> dict:
    job = dict(row)
    job["tags"] = json.loads(job.get("tags") or "[]")
    job["matched_skills"] = json.loads(job.get("matched_skills") or "[]")
    job["score_detail"] = json.loads(job.get("score_detail") or "{}")
    # The card only needs a preview; the full text stays server-side.
    description = job.pop("description", "") or ""
    job["summary"] = description[:420].rstrip() + ("…" if len(description) > 420 else "")
    return job


def get_job(job_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT j.*, s.status FROM jobs j LEFT JOIN job_status s ON s.job_id=j.id "
            "WHERE j.id=?", (job_id,)
        ).fetchone()
    if not row:
        return None
    job = dict(row)
    job["tags"] = json.loads(job.get("tags") or "[]")
    job["matched_skills"] = json.loads(job.get("matched_skills") or "[]")
    job["score_detail"] = json.loads(job.get("score_detail") or "{}")
    return job


def set_status(job_id: str, status: str | None) -> None:
    with connect() as conn:
        if status:
            conn.execute(
                "INSERT INTO job_status(job_id, status, updated_at) VALUES(?,?,?) "
                "ON CONFLICT(job_id) DO UPDATE SET status=excluded.status, "
                "updated_at=excluded.updated_at",
                (job_id, status, now()),
            )
        else:
            conn.execute("DELETE FROM job_status WHERE job_id=?", (job_id,))


def described_ids() -> frozenset[str]:
    """IDs that already have a stored description, so scrapers needing a
    second request per posting can skip the ones we have."""
    with connect() as conn:
        return frozenset(
            r["id"] for r in conn.execute(
                "SELECT id FROM jobs WHERE description IS NOT NULL AND description != ''"
            )
        )


def facets() -> dict:
    """Distinct values for the filter controls, plus corpus counts."""
    with connect() as conn:
        def distinct(column, limit=500):
            return [
                {"value": r[column], "count": r["n"]}
                for r in conn.execute(
                    f"SELECT {column}, COUNT(*) AS n FROM jobs WHERE {column} != '' "
                    f"GROUP BY {column} ORDER BY n DESC LIMIT {limit}"
                )
                if r[column]
            ]

        total = conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()["n"]
        saved = conn.execute(
            "SELECT status, COUNT(*) AS n FROM job_status GROUP BY status"
        ).fetchall()

    return {
        "total": total,
        "companies": distinct("company"),
        "sources": distinct("source"),
        "remote": distinct("remote"),
        "employment_types": distinct("employment_type"),
        "experience_levels": distinct("experience"),
        "status_counts": {r["status"]: r["n"] for r in saved},
    }
