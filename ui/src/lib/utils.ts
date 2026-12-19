import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
import type { Claim, ClaimStatus } from './types'

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs))

export const STATUS_META: Record<ClaimStatus, { label: string; color: string; tone: string }> = {
  UPLOADED: { label: 'Queued', color: '#94a3b8', tone: 'bg-slate-100 text-slate-700 ring-slate-200' },
  PROCESSING: { label: 'Processing', color: '#3b82f6', tone: 'bg-blue-50 text-blue-700 ring-blue-200' },
  SUCCEEDED: { label: 'Approved', color: '#10b981', tone: 'bg-emerald-50 text-emerald-700 ring-emerald-200' },
  NEEDS_REVIEW: { label: 'Needs review', color: '#f59e0b', tone: 'bg-amber-50 text-amber-700 ring-amber-200' },
  FAILED: { label: 'Failed', color: '#ef4444', tone: 'bg-red-50 text-red-700 ring-red-200' },
}

export const confidenceTone = (value: number | null) =>
  value === null ? '#cbd5e1' : value >= 0.85 ? '#10b981' : value >= 0.7 ? '#f59e0b' : '#ef4444'

export const money = (value: string | number | null | undefined) =>
  value === null || value === undefined || value === ''
    ? '-'
    : new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(Number(value))

export const percent = (value: number | null) => (value === null ? '-' : `${Math.round(value * 100)}%`)

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit' })

export const formatSize = (bytes: number) =>
  bytes > 1_048_576 ? `${(bytes / 1_048_576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`

export type RangeKey = 'all' | 'today' | '7d' | '30d' | 'custom'

export interface RangeValue {
  key: RangeKey
  from: string
  to: string
}

export const DEFAULT_RANGE: RangeValue = { key: 'all', from: '', to: '' }

export function inRange(claim: Claim, range: RangeValue): boolean {
  const created = new Date(claim.created_at).getTime()
  const day = 86_400_000
  const now = Date.now()
  switch (range.key) {
    case 'today':
      return new Date(claim.created_at).toDateString() === new Date().toDateString()
    case '7d':
      return created >= now - 7 * day
    case '30d':
      return created >= now - 30 * day
    case 'custom': {
      const from = range.from ? new Date(range.from).getTime() : -Infinity
      const to = range.to ? new Date(range.to).getTime() + day : Infinity
      return created >= from && created < to
    }
    default:
      return true
  }
}
