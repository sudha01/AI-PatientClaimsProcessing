import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useClaims } from '../components/claims-context'
import { Kpi, RangeFilter } from '../components/shared'
import { Badge, Card, CardHeader, Empty, PageHeader } from '../components/ui/kit'
import { RISK_META, risksFor, WATCHLIST, type RiskLevel } from '../lib/risk'
import { DEFAULT_RANGE, inRange, type RangeValue } from '../lib/utils'

export default function Risks() {
  const { claims } = useClaims()
  const [range, setRange] = useState<RangeValue>(DEFAULT_RANGE)
  const [level, setLevel] = useState<'all' | RiskLevel>('all')

  const risks = useMemo(() => risksFor(claims.filter((c) => inRange(c, range))), [claims, range])
  const visible = risks.filter((r) => level === 'all' || r.level === level)
  const count = (l: RiskLevel) => risks.filter((r) => r.level === l).length

  return (
    <>
      <PageHeader title="Risks" subtitle="Healthcare claim processing risks detected across documents" action={<RangeFilter value={range} onChange={setRange} />} />
      <div className="grid grid-cols-3 gap-4">
        {(['high', 'medium', 'low'] as RiskLevel[]).map((l) => (
          <button key={l} className="cursor-pointer text-left" onClick={() => setLevel(level === l ? 'all' : l)}>
            <Kpi label={`${RISK_META[l].label} risk`} value={count(l)} color={RISK_META[l].color} hint={level === l ? 'Filtering, click to clear' : 'Click to filter'} />
          </button>
        ))}
      </div>

      <Card className="mt-6">
        <CardHeader title="Detected risks" subtitle={`${visible.length} item${visible.length === 1 ? '' : 's'}`} />
        {visible.length === 0 ? (
          <Empty>No risks detected.</Empty>
        ) : (
          <ul className="divide-y divide-line">
            {visible.map((r) => (
              <li key={r.id} className="flex items-start gap-4 px-5 py-3.5">
                <Badge className={`${RISK_META[r.level].tone} mt-0.5 w-16 justify-center`}>{RISK_META[r.level].label}</Badge>
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-medium">{r.title}</div>
                  <p className="mt-0.5 text-xs text-slate-600">{r.detail}</p>
                  <div className="mt-1 text-xs text-muted">{r.category}</div>
                </div>
                <Link to={`/documents/${r.claim.document_id}`} className="max-w-48 truncate text-xs font-medium text-brand-600 hover:underline">
                  {r.claim.filename}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="mt-4">
        <CardHeader title="Compliance watchlist" subtitle="Standing healthcare claims risks to keep in mind" />
        <ul className="grid gap-px bg-line md:grid-cols-2">
          {WATCHLIST.map((w) => (
            <li key={w.title} className="bg-white px-5 py-3.5">
              <div className="text-sm font-medium">{w.title}</div>
              <p className="mt-0.5 text-xs text-slate-600">{w.detail}</p>
            </li>
          ))}
        </ul>
      </Card>
    </>
  )
}
