import { useEffect, useMemo, useRef, useState } from 'react'
import type { Facet } from '../types'

type Props = {
  label: string
  options: Facet[]
  selected: string[]
  onChange: (next: string[]) => void
  searchable?: boolean
  format?: (value: string) => string
}

/** Dropdown of checkboxes, optionally filterable when the list is long. */
export function MultiSelect({ label, options, selected, onChange, searchable, format }: Props) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const root = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onDocClick = (e: MouseEvent) => {
      if (root.current && !root.current.contains(e.target as Node)) setOpen(false)
    }
    const onEsc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', onDocClick)
    document.addEventListener('keydown', onEsc)
    return () => {
      document.removeEventListener('mousedown', onDocClick)
      document.removeEventListener('keydown', onEsc)
    }
  }, [open])

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase()
    const list = needle ? options.filter((o) => o.value.toLowerCase().includes(needle)) : options
    return list.slice(0, 200)
  }, [options, query])

  const toggle = (value: string) =>
    onChange(selected.includes(value) ? selected.filter((v) => v !== value) : [...selected, value])

  const display = format ?? ((v: string) => v)
  const summary =
    selected.length === 0 ? label
    : selected.length === 1 ? display(selected[0])
    : `${label} · ${selected.length}`

  return (
    <div className="multiselect" ref={root}>
      <button
        type="button"
        className={`control ${selected.length ? 'control--active' : ''}`}
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
      >
        <span className="multiselect__summary">{summary}</span>
        <span className="multiselect__caret" aria-hidden="true">▾</span>
      </button>

      {open && (
        <div className="popover">
          {searchable && (
            <input
              className="popover__search"
              placeholder={`Filter ${label.toLowerCase()}…`}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              autoFocus
            />
          )}
          <div className="popover__list">
            {visible.length === 0 && <div className="popover__empty">No matches</div>}
            {visible.map((opt) => (
              <label key={opt.value} className="popover__row">
                <input
                  type="checkbox"
                  checked={selected.includes(opt.value)}
                  onChange={() => toggle(opt.value)}
                />
                <span className="popover__label">{display(opt.value)}</span>
                <span className="popover__count">{opt.count}</span>
              </label>
            ))}
          </div>
          {selected.length > 0 && (
            <button type="button" className="popover__clear" onClick={() => onChange([])}>
              Clear {selected.length} selected
            </button>
          )}
        </div>
      )}
    </div>
  )
}
