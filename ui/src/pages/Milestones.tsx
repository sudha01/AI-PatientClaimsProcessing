import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useClaims } from '../components/claims-context'
import { ConfidenceBar, RangeFilter, StatusBadge } from '../components/shared'
import { Card, Empty, PageHeader } from '../components/ui/kit'
import { DEFAULT_RANGE, inRange, money, STATUS_META, type RangeValue } from '../lib/utils'

export default function Milestones() {
  const { claims } = useClaims()
  const [range, setRange] = useState<RangeValue>(DEFAULT_RANGE)

  const groups = useMemo(() => {
    const map = new Map<string, typeof claims>()
    for (const c of claims.filter((x) => inRange(x, range))) {
      const key = new Date(c.created_at).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
      map.set(key, [...(map.get(key) ?? []), c])
    }
    return [...map.entries()]
  }, [claims, range])

  return (
    <>
      <PageHeader title="Milestones" subtitle="Document timeline grouped by upload date" action={<RangeFilter value={range} onChange={setRange} />} />
      {groups.length === 0 ? (
        <Card>
          <Empty>No documents in this period.</Empty>
        </Card>
      ) : (
        <div className="space-y-6">
          {groups.map(([day, items]) => (
            <section key={day}>
              <div className="mb-2 flex items-center gap-3">
                <h2 className="text-sm font-semibold">{day}</h2>
                <span className="text-xs text-muted">{items.length} document{items.length === 1 ? '' : 's'}</span>
              </div>
              <Card className="divide-y divide-line">
                {items.map((c) => (
                  <Link key={c.document_id} to={`/documents/${c.document_id}`} className="flex items-center gap-4 px-5 py-3 hover:bg-slate-50">
                    <span className="size-2.5 shrink-0 rounded-full" style={{ background: STATUS_META[c.status].color }} />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium">{c.filename}</div>
                      <div className="text-xs text-muted">
                        {new Date(c.created_at).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })} - {c.patient_name ?? 'Patient pending'} - {money(c.gross_charges)}
                      </div>
                    </div>
                    <ConfidenceBar value={c.confidence} />
                    <StatusBadge status={c.status} />
                  </Link>
                ))}
              </Card>
            </section>
          ))}
        </div>
      )}
    </>
  )
}
