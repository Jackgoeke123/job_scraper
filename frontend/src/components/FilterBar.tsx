import { MultiSelect } from './MultiSelect'
import { EXPERIENCE_LABEL, SOURCE_LABEL } from '../labels'
import type { Facets, Filters } from '../types'
import { EMPTY_FILTERS } from '../types'

const TYPE_LABEL: Record<string, string> = {
  full_time: 'Full-time',
  internship: 'Internship / Co-op',
  contract: 'Contract',
  part_time: 'Part-time',
}

const REMOTE_LABEL: Record<string, string> = {
  remote: 'Remote',
  hybrid: 'Hybrid',
  onsite: 'On-site',
}

const AGE_OPTIONS = [
  { value: '', label: 'Any time' },
  { value: '3', label: 'Past 3 days' },
  { value: '7', label: 'Past week' },
  { value: '30', label: 'Past month' },
  { value: '90', label: 'Past 3 months' },
]

// Starter queries for each role family the resume points at.
const FAMILY_QUERIES: Record<string, string[]> = {
  software: ['Software Engineer', 'Backend Engineer'],
  security: ['Security Engineer', 'Security Analyst'],
  quant: ['Quantitative', 'Trading'],
  data: ['Data Analyst', 'Data Engineer'],
  finance: ['Financial Analyst', 'Investment'],
  product: ['Consultant', 'Product Manager'],
}

type Props = {
  filters: Filters
  facets: Facets | null
  onChange: (next: Filters) => void
  landing?: boolean
  onSubmit: () => void
}

export function FilterBar({ filters, facets, onChange, landing, onSubmit }: Props) {
  const set = <K extends keyof Filters>(key: K, value: Filters[K]) =>
    onChange({ ...filters, [key]: value })

  const activeCount =
    (filters.q ? 1 : 0) +
    (filters.location ? 1 : 0) +
    filters.company.length +
    filters.source.length +
    filters.remote.length +
    filters.experience.length +
    filters.employment_type.length +
    (filters.posted_within_days ? 1 : 0)

  const experienceOptions = Object.keys(EXPERIENCE_LABEL).map((value) => ({
    value,
    count: facets?.experience_levels?.find((level) => level.value === value)?.count ?? 0,
  }))

  // Suggestions follow the resume, so they differ per person rather than
  // being a hardcoded list of job titles.
  const suggestions = (facets?.profile_families ?? [])
    .flatMap((family) => FAMILY_QUERIES[family] ?? [])
    .slice(0, 6)

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit()
  }

  return (
    <form className={`filters ${landing ? 'filters--hero' : ''}`} onSubmit={submit}>
      {landing && (
        <div className="hero">
          <h2 className="hero__title">What kind of role are you looking for?</h2>
          <p className="hero__sub">
            Your search criteria determine which jobs appear. Best match ranks them by resume fit.
          </p>
        </div>
      )}

      <div className="filters__row filters__row--main">
        <input
          className="control control--search"
          type="search"
          placeholder="Search titles, companies, descriptions…"
          value={filters.q}
          onChange={(e) => set('q', e.target.value)}
        />
        <input
          className="control control--location"
          type="search"
          placeholder="Location (e.g. Boston, NY, Remote)"
          value={filters.location}
          onChange={(e) => set('location', e.target.value)}
        />
        <select
          className="control control--sort"
          value={filters.sort}
          onChange={(e) => set('sort', e.target.value)}
        >
          <option value="score">Best match</option>
          <option value="posted">Newest</option>
          <option value="company">Company A–Z</option>
          <option value="title">Title A–Z</option>
        </select>
        {landing && (
          <button type="submit" className="btn btn--primary btn--search">
            Search jobs
          </button>
        )}
      </div>

      <div className="filters__row">
        <MultiSelect
          label="Experience level"
          options={experienceOptions}
          selected={filters.experience}
          onChange={(v) => set('experience', v)}
          format={(v) => EXPERIENCE_LABEL[v] ?? v}
        />
        <MultiSelect
          label="Company"
          options={facets?.companies ?? []}
          selected={filters.company}
          onChange={(v) => set('company', v)}
          searchable
        />
        <MultiSelect
          label="Work style"
          options={facets?.remote ?? []}
          selected={filters.remote}
          onChange={(v) => set('remote', v)}
          format={(v) => REMOTE_LABEL[v] ?? v}
        />
        <MultiSelect
          label="Job type"
          options={facets?.employment_types ?? []}
          selected={filters.employment_type}
          onChange={(v) => set('employment_type', v)}
          format={(v) => TYPE_LABEL[v] ?? v}
        />
        <MultiSelect
          label="Source"
          options={facets?.sources ?? []}
          selected={filters.source}
          onChange={(v) => set('source', v)}
          format={(v) => SOURCE_LABEL[v] ?? v}
        />

        <select
          className={`control ${filters.posted_within_days ? 'control--active' : ''}`}
          value={filters.posted_within_days ?? ''}
          onChange={(e) => set('posted_within_days', e.target.value ? Number(e.target.value) : null)}
        >
          {AGE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>

        <div className="filters__spacer" />

        <div className="filters__tabs">
          {([null, 'saved', 'applied'] as const).map((tab) => (
            <button
              key={tab ?? 'all'}
              type="button"
              className={`tab ${filters.status === tab ? 'tab--on' : ''}`}
              onClick={() => set('status', tab)}
            >
              {tab === null ? 'All' : tab === 'saved' ? `★ Saved` : '✓ Applied'}
              {tab && facets?.status_counts?.[tab] ? ` ${facets.status_counts[tab]}` : ''}
            </button>
          ))}
        </div>

        {activeCount > 0 && (
          <button type="button" className="control control--clear" onClick={() => onChange(EMPTY_FILTERS)}>
            Clear ({activeCount})
          </button>
        )}
      </div>

      {landing && suggestions.length > 0 && (
        <div className="filters__suggestions">
          <span className="filters__hint">Based on your resume:</span>
          {suggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="chip chip--toggle"
              onClick={() => onChange({ ...filters, q: suggestion })}
            >
              {suggestion}
            </button>
          ))}
        </div>
      )}
    </form>
  )
}
