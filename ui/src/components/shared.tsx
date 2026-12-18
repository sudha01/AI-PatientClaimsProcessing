import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from './ui/kit'
import { cn, confidenceTone, percent, STATUS_META, type RangeKey, type RangeValue } from '../lib/utils'
import type { ClaimStatus } from '../lib/types'

export function StatusBadge({ status }: { status: ClaimStatus }) {
  const meta = STATUS_META[status]
  return <Badge className={meta.tone}>{meta.label}</Badge>
}

export function ConfidenceBar({ value }: { value: number | null }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full" style={{ width: `${(value ?? 0) * 100}%`, background: confidenceTone(value) }} />
      </div>
      <span className="w-9 text-xs tabular-nums text-slate-600">{percent(value)}</span>
    </div>
  )
}

export function Kpi({ label, value, color, hint, to }: { label: string; value: ReactNode; color: string; hint?: string; to?: string }) {
  const body = (
    <div className="rounded-xl border border-line bg-white p-5 shadow-sm transition hover:shadow-md" style={{ borderTop: `3px solid ${color}` }}>
      <div className="eyebrow">{label}</div>
      <div className="mt-2 text-3xl font-semibold tabular-nums">{value}</div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </div>
  )
  return to ? <Link to={to}>{body}</Link> : body
}

const RANGES: { key: RangeKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'today', label: 'Today' },
  { key: '7d', label: 'Past 7 days' },
  { key: '30d', label: 'Past 30 days' },
  { key: 'custom', label: 'Custom' },
]

export function RangeFilter({ value, onChange }: { value: RangeValue; onChange: (v: RangeValue) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="inline-flex rounded-lg border border-line bg-white p-0.5">
        {RANGES.map((r) => (
          <button
            key={r.key}
            onClick={() => onChange({ ...value, key: r.key })}
            className={cn(
              'cursor-pointer rounded-md px-3 py-1.5 text-xs font-medium transition-colors',
              value.key === r.key ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50',
            )}
          >
            {r.label}
          </button>
        ))}
      </div>
      {value.key === 'custom' && (
        <>
          <input type="date" value={value.from} onChange={(e) => onChange({ ...value, from: e.target.value })} className="h-8 rounded-lg border border-line px-2 text-xs" />
          <span className="text-xs text-muted">to</span>
          <input type="date" value={value.to} onChange={(e) => onChange({ ...value, to: e.target.value })} className="h-8 rounded-lg border border-line px-2 text-xs" />
        </>
      )}
    </div>
  )
}
