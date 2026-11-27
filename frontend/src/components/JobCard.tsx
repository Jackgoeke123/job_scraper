import { EXPERIENCE_LABEL, SOURCE_LABEL } from '../labels'
import type { Job, ScoreDetail } from '../types'

const REMOTE_LABEL: Record<string, string> = {
  remote: 'Remote',
  hybrid: 'Hybrid',
  onsite: 'On-site',
}

function scoreTier(score: number): string {
  if (score >= 70) return 'strong'
  if (score >= 45) return 'good'
  if (score >= 25) return 'fair'
  return 'weak'
}

function postedAgo(iso: string | null): string {
  if (!iso) return ''
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000)
  if (Number.isNaN(days) || days < 0) return ''
  if (days === 0) return 'today'
  if (days === 1) return 'yesterday'
  if (days < 30) return `${days}d ago`
  if (days < 365) return `${Math.floor(days / 30)}mo ago`
  return `${Math.floor(days / 365)}y ago`
}

function salary(job: Job): string | null {
  if (!job.salary_min && !job.salary_max) return null
  const fmt = (n: number) => `$${Math.round(n / 1000)}k`
  if (job.salary_min && job.salary_max) return `${fmt(job.salary_min)}–${fmt(job.salary_max)}`
  return fmt((job.salary_min ?? job.salary_max) as number)
}

/** The three signals behind the score, shown as labelled bars. */
function MatchBreakdown({ detail }: { detail: ScoreDetail }) {
  const bars = [
    { label: 'Skills', value: detail.skills_pct, hint: 'Share of your resume skills this posting asks for' },
    { label: 'Wording', value: detail.overlap_pct, hint: 'How closely the description mirrors your resume' },
    { label: 'Title', value: detail.title_pct, hint: 'Whether the title fits a role family from your resume' },
  ]
  return (
    <div className="why">
      <div className="why__head">Why this matches</div>
      <div className="why__bars">
        {bars.map((bar) => (
          <div className="meter" key={bar.label} title={bar.hint}>
            <span className="meter__label">{bar.label}</span>
            <span className="meter__track">
              <span className="meter__fill" style={{ width: `${Math.max(2, bar.value)}%` }} />
            </span>
            <span className="meter__value">{bar.value}</span>
          </div>
        ))}
      </div>
      <ul className="why__reasons">
        {detail.reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
    </div>
  )
}

type Props = {
  job: Job
  onStatus: (id: string, status: string | null) => void
}

export function JobCard({ job, onStatus }: Props) {
  const pay = salary(job)
  const age = postedAgo(job.posted_at)

  return (
    <article className={`card card--${scoreTier(job.score)}`}>
      <div className="card__score" title={`${job.score} / 100 match against your resume`}>
        <span className="card__score-value">{Math.round(job.score)}</span>
        <span className="card__score-unit">match</span>
      </div>

      <div className="card__body">
        <h3 className="card__title">
          <a href={job.url} target="_blank" rel="noopener noreferrer">
            {job.title}
          </a>
        </h3>

        <div className="card__meta">
          <strong>{job.company}</strong>
          {job.location && <span>{job.location}</span>}
          <span className={`pill pill--${job.remote}`}>{REMOTE_LABEL[job.remote] ?? job.remote}</span>
          <span className="pill">{EXPERIENCE_LABEL[job.experience] ?? EXPERIENCE_LABEL.unknown}</span>
          {pay && <span className="pill pill--pay">{pay}</span>}
          {age && <span className="card__age">{age}</span>}
        </div>

        {job.matched_skills.length > 0 && (
          <div className="card__skills">
            {job.matched_skills.slice(0, 10).map((skill) => (
              <span key={skill} className="chip chip--match">{skill}</span>
            ))}
            {job.matched_skills.length > 10 && (
              <span className="chip chip--more">+{job.matched_skills.length - 10}</span>
            )}
          </div>
        )}

        {job.score_detail?.reasons?.length > 0 && <MatchBreakdown detail={job.score_detail} />}

        {job.summary && <p className="card__summary">{job.summary}</p>}

        <div className="card__actions">
          <a className="btn btn--primary" href={job.url} target="_blank" rel="noopener noreferrer">
            View posting ↗
          </a>
          <button
            type="button"
            className={`btn ${job.status === 'saved' ? 'btn--on' : ''}`}
            onClick={() => onStatus(job.id, job.status === 'saved' ? null : 'saved')}
          >
            {job.status === 'saved' ? '★ Saved' : '☆ Save'}
          </button>
          <button
            type="button"
            className={`btn ${job.status === 'applied' ? 'btn--on' : ''}`}
            onClick={() => onStatus(job.id, job.status === 'applied' ? null : 'applied')}
          >
            {job.status === 'applied' ? '✓ Applied' : 'Mark applied'}
          </button>
          <button type="button" className="btn btn--ghost" onClick={() => onStatus(job.id, 'hidden')}>
            Hide
          </button>
          <span className="card__source">via {SOURCE_LABEL[job.source] ?? job.source}</span>
        </div>
      </div>
    </article>
  )
}
