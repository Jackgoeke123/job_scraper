# job_scraper

A personal job search engine. It pulls openings from company and remote job
boards, scores every posting against your resume, and serves them in a
filterable web UI that explains why each result fits -- with a direct link back
to the original listing.

```
./run.sh        # build + serve on http://localhost:8000
./run.sh dev    # Vite hot reload on :5173, API on :8000
```

First launch creates the Python venv and installs npm packages. Then click
**↻ Refresh jobs** to populate the database.

The app opens on a search screen rather than a result dump: enter keywords,
set any filters, and hit **Search jobs**. Select **Experience level → Entry
level** to find early-career roles across job types, including internships and
co-ops. Levels come from the board when available and are otherwise inferred
from the title and requirements. Postings without a clear level appear under
**Level unspecified**. Existing postings are classified on startup.

Each keyword must appear somewhere in the posting. All jobs that match the
keywords and selected filters are included, including jobs with a zero match
score. **Best match** orders those jobs by resume score. An empty search
browses every job you haven't hidden.

## How it works

```
Public job boards ──► scrapers ──► SQLite ──► resume matcher ──► FastAPI ──► React UI
```

**Sources.** Greenhouse, Lever, Ashby, and SmartRecruiters provide company
postings. RemoteOK and [Remotive](https://remotive.com/remote-jobs/api) supply
remote listings from their public feeds. Listings link back to the original
source. The Remotive feed is delayed by 24 hours and cached for six hours
while the server is running.

**Matching.** Everything is computed locally -- no API key, no per-job cost.
Your resume is parsed (`.docx`, `.pdf`, or `.txt`), reduced to a skill set and
a set of role families, and each posting gets a 0-100 score blending three
signals:

| Signal | Weight | What it measures |
|---|---|---|
| Skills | 45% | Share of your resume's skills the posting asks for, IDF-weighted so rare skills count more |
| Wording | 30% | TF-IDF cosine similarity between resume text and posting text |
| Title | 25% | Whether the title belongs to a role family your resume points at, with a penalty for senior/staff/director roles |

Each signal is first rescaled against the corpus itself -- the median posting
sits at zero, the 98th percentile at one -- so the score is just that blend as
a percentage, with no fudge factor. This matters: raw cosine between a
one-page resume and a long posting never exceeds ~0.10, and no posting ever
asks for a whole resume, so unscaled components would leave both weights
largely decorative. The bands are measured on every run, so swapping in a
different resume recalibrates automatically.

Every card shows the three component bars plus plain-language reasons ("Asks
for 11 of your 47 resume skills, led by Trading, C++, Linux"), so the number
is never a black box.

## Adding companies

Board tokens live in `backend/app/companies.py` -- the slug from a careers URL:

```python
GREENHOUSE = [..., "newcompany"]   # job-boards.greenhouse.io/newcompany
LEVER      = [..., "newcompany"]   # jobs.lever.co/newcompany
ASHBY      = [..., "newcompany"]   # jobs.ashbyhq.com/newcompany
SMARTRECRUITERS = [..., "newcompany"]  # jobs.smartrecruiters.com/newcompany
```

Verify a token before adding it:

```bash
curl -s "https://boards-api.greenhouse.io/v1/boards/<token>/jobs" | head -c 200
```

A board that fails is reported in the run summary and keeps its previous
postings. Pruning is suppressed entirely if at least half the boards fail.

## Using a different resume

The matcher reads `~/Desktop/Jonathan Goeke RESUME.docx` by default
(`DEFAULT_RESUME` in `backend/app/config.py`). To switch at runtime:

```bash
curl -X POST localhost:8000/api/profile \
  -H 'Content-Type: application/json' \
  -d '{"path": "/path/to/resume.pdf"}'
```

That re-parses the resume and re-scores the whole corpus. Edit
`backend/app/skills.py` to teach it skills it doesn't yet recognize.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/jobs` | Search by `q`, `location`, `company`, `source`, `remote`, `employment_type`, `experience`, `posted_within_days`, or `status`. Use `sort`, `limit`, and `offset` for ordering and pagination. API callers may also opt into `skills` or `min_score`. |
| `GET /api/jobs/{id}` | One posting with its full description |
| `POST /api/jobs/{id}/status` | Mark `saved`, `applied`, `hidden`, or `null` to clear |
| `GET /api/facets` | Filter options and counts |
| `GET /api/status` | Corpus size, last run report, scrape progress |
| `POST /api/refresh` | Re-scrape every board (runs in the background) |
| `GET`/`POST /api/profile` | Read or change the resume driving the match |

## Layout

```
backend/
  app/
    main.py        FastAPI routes, serves the built frontend
    pipeline.py    scrape -> store -> score orchestration
    scrapers/      one module per board provider
    matching.py    TF-IDF scoring engine
    skills.py      skill taxonomy and role families
    resume.py      .docx / .pdf / .txt text extraction
    db.py          SQLite schema and queries
    companies.py   board tokens to scrape
  data/jobs.db     scraped corpus (gitignored)
frontend/src/
  App.tsx          layout, search state, pagination
  components/      FilterBar (search + filters), JobCard (result + why it
                   matched), MultiSelect
```

Scoring streams the corpus in two passes -- one sampled pass to learn document
frequencies and signal bands, one batched pass to score and persist -- so peak
memory stays flat however many boards you add.

Postings are keyed by `source:board:id`, so re-scraping updates in place
rather than duplicating. Listings that disappear from their board are pruned.

The UI credits and links back to RemoteOK and Remotive.
