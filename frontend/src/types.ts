export type ScoreDetail = {
  skills_pct: number
  overlap_pct: number
  title_pct: number
  reasons: string[]
}

export type Job = {
  id: string
  source: string
  company: string
  title: string
  url: string
  location: string
  department: string
  employment_type: string
  experience: string
  remote: string
  posted_at: string | null
  salary_min: number | null
  salary_max: number | null
  tags: string[]
  score: number
  matched_skills: string[]
  score_detail: ScoreDetail
  summary: string
  status: string | null
}

export type JobsResponse = {
  total: number
  limit: number
  offset: number
  jobs: Job[]
}

export type Facet = { value: string; count: number }

export type Facets = {
  total: number
  companies: Facet[]
  sources: Facet[]
  remote: Facet[]
  employment_types: Facet[]
  experience_levels: Facet[]
  status_counts: Record<string, number>
  all_sources: string[]
  profile_skills: string[]
  profile_families: string[]
}

export type Status = {
  running: boolean
  phase: string
  boards_done: number
  boards_total: number
  resume_path: string | null
  job_count: number
  last_report: {
    fetched: number
    new: number
    removed: number
    seconds: number
    finished_at: string
    errors: { board: string; error: string }[]
  } | null
}

export type Filters = {
  q: string
  location: string
  company: string[]
  source: string[]
  remote: string[]
  employment_type: string[]
  experience: string[]
  posted_within_days: number | null
  status: string | null
  sort: string
}

export const EMPTY_FILTERS: Filters = {
  q: '',
  location: '',
  company: [],
  source: [],
  remote: [],
  employment_type: [],
  experience: [],
  posted_within_days: null,
  status: null,
  sort: 'score',
}
