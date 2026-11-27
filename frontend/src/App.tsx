import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import { FilterBar } from './components/FilterBar'
import { JobCard } from './components/JobCard'
import type { Facets, Filters, JobsResponse, Status } from './types'
import { EMPTY_FILTERS } from './types'

/** Debounce filter changes so typing doesn't fire a request per keystroke. */
function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(id)
  }, [value, ms])
  return debounced
}

export function App() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS)
  const [page, setPage] = useState(0)
  const [data, setData] = useState<JobsResponse | null>(null)
  const [facets, setFacets] = useState<Facets | null>(null)
  const [status, setStatus] = useState<Status | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  // The landing screen shows the search form only; nothing is fetched until
  // the first search, so you choose the criteria instead of being handed a
  // default list of 24k postings.
  const [hasSearched, setHasSearched] = useState(false)

  const debouncedFilters = useDebounced(filters, 250)
  const requestId = useRef(0)

  // Page resets with the filter change itself; doing it in an effect would
  // fire one request against the stale page before the corrected one.
  const updateFilters = useCallback((next: Filters) => {
    setFilters(next)
    setPage(0)
  }, [])

  useEffect(() => {
    if (!hasSearched || debouncedFilters !== filters) return
    const id = ++requestId.current
    setLoading(true)
    api.jobs(debouncedFilters, page)
      .then((res) => {
        if (id === requestId.current) {
          setData(res)
          setError(null)
        }
      })
      .catch((e) => id === requestId.current && setError(String(e)))
      .finally(() => id === requestId.current && setLoading(false))
    return () => { requestId.current += 1 }
  }, [debouncedFilters, filters, page, reloadKey, hasSearched])

  const loadMeta = useCallback(() => {
    api.facets().then(setFacets).catch(() => {})
    api.status().then(setStatus).catch(() => {})
  }, [])

  useEffect(loadMeta, [loadMeta])

  // While a scrape runs, poll until it finishes, then reload everything.
  useEffect(() => {
    if (!status?.running) return
    const id = setInterval(async () => {
      const next = await api.status().catch(() => null)
      if (!next) return
      setStatus(next)
      if (!next.running) {
        loadMeta()
        setReloadKey((k) => k + 1)
      }
    }, 2000)
    return () => clearInterval(id)
  }, [status?.running, loadMeta])

  const onStatusChange = async (id: string, next: string | null) => {
    await api.setStatus(id, next)
    setData((prev) =>
      prev
        ? {
            ...prev,
            // Hiding removes the card immediately; other states just update it.
            jobs: next === 'hidden' && !filters.status
              ? prev.jobs.filter((j) => j.id !== id)
              : prev.jobs.map((j) => (j.id === id ? { ...j, status: next } : j)),
          }
        : prev,
    )
    api.facets().then(setFacets).catch(() => {})
  }

  const onRefresh = async () => {
    const res = await api.refresh()
    if (res.started) setStatus((s) => (s ? { ...s, running: true, phase: 'starting' } : s))
  }

  const totalPages = data ? Math.ceil(data.total / api.pageSize) : 0
  const report = status?.last_report

  return (
    <div className="app">
      <header className="header">
        <div className="header__brand">
          <h1>Job Scraper</h1>
          <p className="header__sub">
            {status ? `${status.job_count.toLocaleString()} postings` : 'loading…'}
            {report && ` · refreshed ${new Date(report.finished_at).toLocaleString()}`}
            {status?.resume_path && ` · matching ${status.resume_path.split('/').pop()}`}
          </p>
        </div>

        <div className="header__actions">
          {status?.running ? (
            <span className="refresh-state">
              {status.phase === 'scraping'
                ? `Scraping ${status.boards_done}/${status.boards_total} boards…`
                : 'Scoring matches…'}
            </span>
          ) : (
            <button type="button" className="btn btn--primary" onClick={onRefresh}>
              ↻ Refresh jobs
            </button>
          )}
        </div>
      </header>

      <FilterBar
        filters={filters}
        facets={facets}
        onChange={updateFilters}
        landing={!hasSearched}
        onSubmit={() => {
          setPage(0)
          if (hasSearched) setReloadKey((k) => k + 1)
          else setHasSearched(true)
        }}
      />

      {!hasSearched ? (
        <section className="standby">
          <p>
            {facets
              ? `${facets.total.toLocaleString()} postings from ${facets.companies.length} companies are loaded and scored.`
              : 'Loading corpus…'}
          </p>
          <p className="standby__hint">
            Search with no keywords to browse everything, ranked by how well it matches you.
          </p>
        </section>
      ) : (
      <main className="results">
        <div className="results__head">
          <span>
            {loading && !data ? 'Searching…' : `${(data?.total ?? 0).toLocaleString()} matching jobs`}
          </span>
          {totalPages > 1 && (
            <span className="results__page">Page {page + 1} of {totalPages.toLocaleString()}</span>
          )}
        </div>

        {error && <div className="notice notice--error">Could not load jobs: {error}</div>}

        {!error && data?.jobs.length === 0 && (
          <div className="notice">
            No jobs match this search. Try changing the keywords or clearing a filter.
          </div>
        )}

        <div className={`results__list ${loading ? 'results__list--loading' : ''}`}>
          {data?.jobs.map((job) => (
            <JobCard key={job.id} job={job} onStatus={onStatusChange} />
          ))}
        </div>

        {totalPages > 1 && (
          <nav className="pager">
            <button type="button" className="btn" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
              ← Previous
            </button>
            <span>{page + 1} / {totalPages.toLocaleString()}</span>
            <button
              type="button"
              className="btn"
              disabled={page + 1 >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next →
            </button>
          </nav>
        )}
      </main>
      )}

      <footer className="footer">
        Sources include Greenhouse, Lever, Ashby, SmartRecruiters,{' '}
        <a href="https://remoteok.com" target="_blank" rel="noopener noreferrer">RemoteOK</a> and{' '}
        <a href="https://remotive.com" target="_blank" rel="noopener noreferrer">Remotive</a>.
        {report?.errors?.length ? ` ${report.errors.length} board(s) failed on the last run.` : ''}
      </footer>
    </div>
  )
}
