import { AlertTriangle, CheckCircle2, ExternalLink, Save, Search, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useClaims } from '../components/claims-context'
import { ConfidenceBar, RangeFilter, StatusBadge } from '../components/shared'
import { Badge, Button, Card, CardHeader, Empty, Field, Input, PageHeader, Select } from '../components/ui/kit'
import { api } from '../lib/api'
import type { Claim, ClaimResult, ClaimStatus, Extracted, LogEntry } from '../lib/types'
import { cn, DEFAULT_RANGE, formatDate, inRange, money, STATUS_META, type RangeValue } from '../lib/utils'

interface Form {
  patient_name: string
  patient_dob: string
  codes: string
  gross_charges: string
  insurance_paid: string
  discount: string
  patient_responsibility: string
}

type Errors = Partial<Record<keyof Form, string>>

const toForm = (e: Extracted | null): Form => ({
  patient_name: e?.patient_name ?? '',
  patient_dob: e?.patient_dob ?? '',
  codes: (e?.codes ?? []).join(', '),
  gross_charges: e?.gross_charges ?? '',
  insurance_paid: e?.insurance_paid ?? '',
  discount: e?.discount ?? '',
  patient_responsibility: e?.patient_responsibility ?? '',
})

const amount = (v: string) => (v.trim() === '' ? null : Number(v))

function validate(f: Form): Errors {
  const errors: Errors = {}
  if (!f.patient_name.trim()) errors.patient_name = 'Patient name is required'
  if (!f.patient_dob) errors.patient_dob = 'Date of birth is required'
  else if (new Date(f.patient_dob) > new Date()) errors.patient_dob = 'Date of birth cannot be in the future'
  if (!f.codes.split(',').some((c) => c.trim())) errors.codes = 'At least one NDC or CPT code is required'
  for (const key of ['gross_charges', 'insurance_paid', 'discount', 'patient_responsibility'] as const) {
    const n = amount(f[key])
    if (n === null) errors[key] = 'Required'
    else if (Number.isNaN(n)) errors[key] = 'Must be a number'
    else if (n < 0) errors[key] = 'Cannot be negative'
  }
  const [g, p] = [amount(f.gross_charges), amount(f.insurance_paid)]
  if (!errors.insurance_paid && g !== null && p !== null && p > g) errors.insurance_paid = 'Cannot exceed gross charges'
  return errors
}

function LogPanel({ claim }: { claim: Claim }) {
  const [entries, setEntries] = useState<LogEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let live = true
    const load = () =>
      api
        .getLogs(claim.document_id)
        .then((r) => live && (setEntries(r.entries), setError(null)))
        .catch((e) => live && setError(e instanceof Error ? e.message : 'Failed to load logs'))
    void load()
    const timer = setInterval(() => void load(), 3000)
    return () => {
      live = false
      clearInterval(timer)
    }
  }, [claim.document_id, claim.updated_at])

  const tone = { info: 'text-slate-300', warning: 'text-amber-300', error: 'text-red-400' }
  return (
    <div className="p-5">
      <div className="mb-2 text-xs text-muted">Processing log read from blob storage ({claim.document_id}.log.jsonl)</div>
      <div className="max-h-[560px] overflow-y-auto rounded-lg bg-slate-900 p-4 font-mono text-xs leading-relaxed">
        {error && <div className="text-red-400">{error}</div>}
        {entries?.length === 0 && <div className="text-slate-500">No log entries yet.</div>}
        {entries?.map((e, i) => (
          <div key={i} className={tone[e.level] ?? tone.info}>
            <span className="text-slate-500">{new Date(e.ts).toLocaleTimeString('en-US', { hour12: false })}</span>{' '}
            <span className="inline-block w-28 text-sky-300">{e.step}</span> {e.message}
          </div>
        ))}
      </div>
    </div>
  )
}

function Review({ claim }: { claim: Claim }) {
  const { refresh } = useClaims()
  const navigate = useNavigate()
  const [result, setResult] = useState<ClaimResult | null>(null)
  const [form, setForm] = useState<Form>(toForm(null))
  const [touched, setTouched] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const [tab, setTab] = useState<'form' | 'pdf' | 'logs'>('form')

  const settled = claim.status === 'SUCCEEDED' || claim.status === 'NEEDS_REVIEW' || claim.status === 'FAILED'
  useEffect(() => {
    if (!settled) return
    let live = true
    api
      .getResult(claim.document_id)
      .then((r) => {
        if (!live) return
        setResult(r)
        setForm(toForm(r.extracted))
        setTouched(false)
        setMessage(null)
      })
      .catch(() => live && setResult(null))
    return () => {
      live = false
    }
  }, [claim.document_id, claim.updated_at, settled])

  const errors = useMemo(() => validate(form), [form])
  const shown = touched ? errors : {}
  const set = (key: keyof Form) => (e: { target: { value: string } }) => {
    setForm((prev) => ({ ...prev, [key]: e.target.value }))
    setMessage(null)
  }

  const [g, p, d, o] = [amount(form.gross_charges), amount(form.insurance_paid), amount(form.discount), amount(form.patient_responsibility)]
  const expected = g !== null && p !== null && d !== null ? g - p - d : null
  const mismatch = expected !== null && o !== null && Math.abs(expected - o) > 0.01

  async function save() {
    setTouched(true)
    if (Object.keys(errors).length) return
    setBusy(true)
    try {
      const saved = await api.saveReview(claim.document_id, {
        patient_name: form.patient_name.trim(),
        patient_dob: form.patient_dob,
        codes: form.codes.split(',').map((c) => c.trim()).filter(Boolean),
        gross_charges: form.gross_charges,
        insurance_paid: form.insurance_paid,
        discount: form.discount,
        patient_responsibility: form.patient_responsibility,
        confidence: 1,
      })
      setResult(saved)
      setMessage({ ok: saved.status === 'SUCCEEDED', text: saved.status === 'SUCCEEDED' ? 'Saved and approved.' : 'Saved. Still needs review, see findings.' })
      await refresh()
    } catch (e) {
      setMessage({ ok: false, text: e instanceof Error ? e.message : 'Save failed' })
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm(`Remove ${claim.filename}? This deletes the document and its results.`)) return
    await api.remove(claim.document_id)
    await refresh()
    navigate('/documents')
  }

  const issues = [...(result?.findings.filter((f) => f.severity !== 'info') ?? [])]

  return (
    <Card className="flex min-w-0 flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-4">
        <div className="min-w-0">
          <h3 className="truncate text-sm font-semibold">{claim.filename}</h3>
          <p className="mt-0.5 text-xs text-muted">
            {claim.page_count ?? '-'} pages - {claim.text_source ?? 'pending'} - {formatDate(claim.created_at)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={claim.status} />
          <a href={api.pdfUrl(claim.document_id)} target="_blank" rel="noreferrer">
            <Button variant="outline" size="sm">
              <ExternalLink size={14} /> View source
            </Button>
          </a>
          <Button variant="ghost" size="sm" onClick={() => void remove()} aria-label="Remove">
            <Trash2 size={15} />
          </Button>
        </div>
      </div>

      <div className="flex gap-1 border-b border-line px-3 pt-2">
        {(['form', 'pdf', 'logs'] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={cn('cursor-pointer border-b-2 px-3 py-2 text-sm font-medium', tab === t ? 'border-brand-600 text-brand-700' : 'border-transparent text-muted hover:text-ink')}
          >
            {t === 'form' ? 'Extracted data' : t === 'pdf' ? 'Document' : 'Logs'}
          </button>
        ))}
      </div>

      {tab === 'logs' ? (
        <LogPanel claim={claim} />
      ) : tab === 'pdf' ? (
        <iframe title="Claim PDF" src={api.pdfUrl(claim.document_id)} className="h-[640px] w-full rounded-b-xl" />
      ) : !settled ? (
        <Empty>This document is still being processed. Results will appear automatically.</Empty>
      ) : (
        <div className="space-y-5 p-5">
          {claim.status === 'FAILED' && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              Processing failed: {claim.error ?? 'unknown error'}. You can enter the data manually and save.
            </div>
          )}

          <div className="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-3">
            <span className="text-xs font-medium text-slate-600">Extraction confidence</span>
            <ConfidenceBar value={claim.confidence} />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Patient name" error={shown.patient_name}>
              <Input value={form.patient_name} onChange={set('patient_name')} invalid={!!shown.patient_name} />
            </Field>
            <Field label="Date of birth" error={shown.patient_dob}>
              <Input type="date" value={form.patient_dob} max={new Date().toISOString().slice(0, 10)} onChange={set('patient_dob')} invalid={!!shown.patient_dob} />
            </Field>
            <div className="sm:col-span-2">
              <Field label="NDC / CPT codes" hint="Comma separated" error={shown.codes}>
                <Input value={form.codes} onChange={set('codes')} invalid={!!shown.codes} />
              </Field>
            </div>
            {(
              [
                ['gross_charges', 'Gross charges'],
                ['insurance_paid', 'Insurance paid'],
                ['discount', 'Rx discount'],
                ['patient_responsibility', 'Patient responsibility'],
              ] as const
            ).map(([key, label]) => (
              <Field key={key} label={label} error={shown[key]}>
                <div className="relative">
                  <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-muted">$</span>
                  <Input type="number" step="0.01" min="0" className="pl-6" value={form[key]} onChange={set(key)} invalid={!!shown[key]} />
                </div>
              </Field>
            ))}
          </div>

          {mismatch && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              Gross - insurance paid - discount = {money(expected)}, but patient responsibility is {money(o)}.
            </div>
          )}

          {issues.length > 0 && (
            <div>
              <div className="eyebrow mb-2">Findings</div>
              <ul className="space-y-2">
                {issues.map((f, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm">
                    <Badge className={f.severity === 'error' ? 'bg-red-50 text-red-700 ring-red-200' : 'bg-amber-50 text-amber-700 ring-amber-200'}>{f.code}</Badge>
                    <span className="text-slate-700">{f.message}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex items-center justify-between border-t border-line pt-4">
            <span className={cn('flex items-center gap-1.5 text-sm', message?.ok ? 'text-emerald-600' : 'text-amber-700')}>
              {message && (message.ok ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />)}
              {message?.text}
            </span>
            <Button onClick={() => void save()} disabled={busy}>
              <Save size={15} /> {busy ? 'Saving...' : 'Save & revalidate'}
            </Button>
          </div>
        </div>
      )}
    </Card>
  )
}

export default function Documents() {
  const { claims, loading } = useClaims()
  const { id } = useParams()
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState<'ALL' | ClaimStatus>('ALL')
  const [range, setRange] = useState<RangeValue>(DEFAULT_RANGE)

  const filtered = useMemo(
    () =>
      claims.filter(
        (c) =>
          inRange(c, range) &&
          (status === 'ALL' || c.status === status) &&
          `${c.filename} ${c.patient_name ?? ''}`.toLowerCase().includes(query.toLowerCase()),
      ),
    [claims, query, status, range],
  )
  const selected = claims.find((c) => c.document_id === id)

  return (
    <>
      <PageHeader title="Documents" subtitle="Select a document to review and correct extracted data" action={<RangeFilter value={range} onChange={setRange} />} />
      <div className="grid gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Card className="self-start">
          <div className="flex gap-2 border-b border-line p-3">
            <div className="relative flex-1">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <Input className="pl-8" placeholder="Search file or patient" value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            <Select className="w-40" value={status} onChange={(e) => setStatus(e.target.value as 'ALL' | ClaimStatus)}>
              <option value="ALL">All statuses</option>
              {(Object.keys(STATUS_META) as ClaimStatus[]).map((s) => (
                <option key={s} value={s}>
                  {STATUS_META[s].label}
                </option>
              ))}
            </Select>
          </div>
          {loading ? (
            <Empty>Loading...</Empty>
          ) : filtered.length === 0 ? (
            <Empty>
              No documents match. <Link to="/upload" className="text-brand-600 hover:underline">Upload one</Link>.
            </Empty>
          ) : (
            <ul className="max-h-[70vh] divide-y divide-line overflow-y-auto">
              {filtered.map((c) => (
                <li key={c.document_id}>
                  <Link to={`/documents/${c.document_id}`} className={cn('block px-4 py-3 transition-colors hover:bg-slate-50', c.document_id === id && 'bg-brand-50')}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-medium">{c.filename}</span>
                      <StatusBadge status={c.status} />
                    </div>
                    <div className="mt-1.5 flex items-center justify-between gap-2 text-xs text-muted">
                      <span className="truncate">{c.patient_name ?? 'Patient pending'} - {money(c.gross_charges)}</span>
                      <ConfidenceBar value={c.confidence} />
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {selected ? (
          <Review key={selected.document_id} claim={selected} />
        ) : (
          <Card>
            <CardHeader title="Review" />
            <Empty>{id && !loading ? 'Document not found.' : 'Select a document from the list.'}</Empty>
          </Card>
        )}
      </div>
    </>
  )
}
