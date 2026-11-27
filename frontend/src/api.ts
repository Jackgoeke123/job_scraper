import type { Facets, Filters, Job, JobsResponse, Status } from './types'

const PAGE_SIZE = 25

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

/** Turn the filter state into the query string the backend expects. */
export function buildQuery(filters: Filters, page: number): string {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  if (filters.location.trim()) params.set('location', filters.location.trim())
  for (const key of ['company', 'source', 'remote', 'employment_type', 'experience'] as const) {
    for (const value of filters[key]) params.append(key, value)
  }
  if (filters.posted_within_days) params.set('posted_within_days', String(filters.posted_within_days))
  if (filters.status) params.set('status', filters.status)
  params.set('sort', filters.sort)
  params.set('limit', String(PAGE_SIZE))
  params.set('offset', String(page * PAGE_SIZE))
  return params.toString()
}

export const api = {
  pageSize: PAGE_SIZE,
  jobs: (filters: Filters, page: number) =>
    get<JobsResponse>(`/api/jobs?${buildQuery(filters, page)}`),
  job: (id: string) => get<Job>(`/api/jobs/${encodeURIComponent(id)}`),
  facets: () => get<Facets>('/api/facets'),
  status: () => get<Status>('/api/status'),
  refresh: () => post<{ started: boolean; reason?: string }>('/api/refresh'),
  setStatus: (id: string, status: string | null) =>
    post<{ status: string | null }>(`/api/jobs/${encodeURIComponent(id)}/status`, { status }),
  setResume: (path: string) => post<unknown>('/api/profile', { path }),
}
