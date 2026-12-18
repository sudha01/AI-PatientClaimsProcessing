import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, Bar, BarChart, XAxis, YAxis } from 'recharts'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useClaims } from '../components/claims-context'
import { Kpi, RangeFilter } from '../components/shared'
import { Card, CardHeader, Empty, PageHeader } from '../components/ui/kit'
import { RISK_META, risksFor, type RiskLevel } from '../lib/risk'
import type { ClaimStatus } from '../lib/types'
import { confidenceTone, DEFAULT_RANGE, inRange, money, percent, STATUS_META, type RangeValue } from '../lib/utils'

interface Slice {
  name: string
  value: number
  color: string
}

function Donut({ data, empty }: { data: Slice[]; empty: string }) {
  const total = data.reduce((sum, d) => sum + d.value, 0)
  if (!total) return <Empty>{empty}</Empty>
  return (
    <div className="flex items-center gap-4 p-5">
      <div className="h-40 w-40 shrink-0">
        <ResponsiveContainer>
          <PieChart>
            <Pie data={data} dataKey="value" innerRadius={48} outerRadius={72} paddingAngle={2} stroke="none">
              {data.map((d) => (
                <Cell key={d.name} fill={d.color} />
              ))}
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <table className="w-full text-xs">
        <thead>
          <tr className="eyebrow text-left">
            <th className="pb-1 font-semibold">Label</th>
            <th className="pb-1 text-right font-semibold">Count</th>
            <th className="pb-1 text-right font-semibold">%</th>
          </tr>
        </thead>
        <tbody>
          {data.map((d) => (
            <tr key={d.name} className="border-t border-line">
              <td className="py-1.5">
                <span className="mr-2 inline-block size-2 rounded-full" style={{ background: d.color }} />
                {d.name}
              </td>
              <td className="py-1.5 text-right tabular-nums">{d.value}</td>
              <td className="py-1.5 text-right tabular-nums text-muted">{Math.round((d.value / total) * 100)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function Dashboard() {
  const { claims } = useClaims()
  const navigate = useNavigate()
  const [range, setRange] = useState<RangeValue>(DEFAULT_RANGE)

  const scoped = useMemo(() => claims.filter((c) => inRange(c, range)), [claims, range])
  const stats = useMemo(() => {
    const count = (s: ClaimStatus) => scoped.filter((c) => c.status === s).length
    const scored = scoped.filter((c) => c.confidence !== null)
    const avg = scored.length ? scored.reduce((sum, c) => sum + (c.confidence ?? 0), 0) / scored.length : null
    const risks = risksFor(scoped)
    const byLevel = (l: RiskLevel) => risks.filter((r) => r.level === l).length
    const bands = [
      { name: 'High (85%+)', value: scored.filter((c) => (c.confidence ?? 0) >= 0.85).length, color: '#10b981' },
      { name: 'Medium (70-84%)', value: scored.filter((c) => (c.confidence ?? 0) >= 0.7 && (c.confidence ?? 0) < 0.85).length, color: '#f59e0b' },
      { name: 'Low (<70%)', value: scored.filter((c) => (c.confidence ?? 0) < 0.7).length, color: '#ef4444' },
    ]
    const patientTotal = scoped.reduce((sum, c) => sum + Number(c.patient_responsibility ?? 0), 0)
    return {
      total: scoped.length,
      approved: count('SUCCEEDED'),
      review: count('NEEDS_REVIEW'),
      failed: count('FAILED'),
      inFlight: count('UPLOADED') + count('PROCESSING'),
      avg,
      patientTotal,
      status: (Object.keys(STATUS_META) as ClaimStatus[])
        .map((s) => ({ name: STATUS_META[s].label, value: count(s), color: STATUS_META[s].color }))
        .filter((d) => d.value),
      risk: (['high', 'medium', 'low'] as RiskLevel[]).map((l) => ({ name: RISK_META[l].label, value: byLevel(l), color: RISK_META[l].color })).filter((d) => d.value),
      bands: bands.filter((d) => d.value),
      bars: scored.slice(0, 12).map((c) => ({ id: c.document_id, name: c.filename.length > 24 ? `${c.filename.slice(0, 22)}...` : c.filename, value: Math.round((c.confidence ?? 0) * 100) })),
    }
  }, [scoped])

  return (
    <>
      <PageHeader title="At a glance" subtitle="Live overview of patient claim processing" action={<RangeFilter value={range} onChange={setRange} />} />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Kpi label="Documents" value={stats.total} color="#3b82f6" hint={`${stats.inFlight} in progress`} to="/documents" />
        <Kpi label="Approved" value={stats.approved} color="#10b981" hint="Passed all checks" />
        <Kpi label="Needs review" value={stats.review} color="#f59e0b" hint="Human review required" to="/documents" />
        <Kpi label="Failed" value={stats.failed} color="#ef4444" hint="Could not process" />
        <Kpi label="Avg confidence" value={percent(stats.avg)} color="#8b5cf6" hint={`Patient owes ${money(stats.patientTotal)}`} />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="Claims by status" subtitle="Share of documents" />
          <Donut data={stats.status} empty="No documents yet" />
        </Card>
        <Card>
          <CardHeader title="Risks by severity" subtitle="Derived from validation findings" />
          <Donut data={stats.risk} empty="No risks detected" />
        </Card>
        <Card>
          <CardHeader title="Confidence bands" subtitle="Extraction quality" />
          <Donut data={stats.bands} empty="No scored documents" />
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Document confidence" subtitle="Most recent documents, click a bar to review" />
        {stats.bars.length === 0 ? (
          <Empty>No scored documents yet. Upload a claim to get started.</Empty>
        ) : (
          <div className="p-5" style={{ height: stats.bars.length * 34 + 40 }}>
            <ResponsiveContainer>
              <BarChart data={stats.bars} layout="vertical" margin={{ left: 10, right: 30 }}>
                <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={180} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => `${v}%`} cursor={{ fill: '#f1f5f9' }} />
                <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={16} cursor="pointer" onClick={(d) => navigate(`/documents/${(d as unknown as { id: string }).id}`)}>
                  {stats.bars.map((b) => (
                    <Cell key={b.id} fill={confidenceTone(b.value / 100)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>
    </>
  )
}
