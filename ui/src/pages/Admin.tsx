import { useCallback, useEffect, useState } from 'react'
import { Button, Card, CardHeader, PageHeader } from '../components/ui/kit'
import { API_URL, api } from '../lib/api'
import type { Health } from '../lib/types'
import { cn } from '../lib/utils'

const LABELS: Record<string, string> = {
  floci: 'Floci (Blob / Table / Queue)',
  ollama: 'Ollama (LLM + embeddings)',
  chroma: 'Chroma (vector store)',
}

export default function Admin() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  const check = useCallback(async () => {
    try {
      setHealth(await api.health())
      setError(null)
    } catch (e) {
      setHealth(null)
      setError(e instanceof Error ? e.message : 'API unreachable')
    }
  }, [])

  useEffect(() => {
    void check()
  }, [check])

  return (
    <>
      <PageHeader title="Admin" subtitle="Service health for the local pipeline" action={<Button variant="outline" onClick={() => void check()}>Re-check</Button>} />
      <Card>
        <CardHeader title="Services" subtitle={`API: ${API_URL}`} />
        <ul className="divide-y divide-line">
          <li className="flex items-center justify-between px-5 py-3 text-sm">
            <span>Claims API</span>
            <Dot ok={!error} />
          </li>
          {Object.entries(health?.checks ?? {}).map(([name, ok]) => (
            <li key={name} className="flex items-center justify-between px-5 py-3 text-sm">
              <span>{LABELS[name] ?? name}</span>
              <Dot ok={ok} />
            </li>
          ))}
        </ul>
        {error && <div className="border-t border-line px-5 py-3 text-sm text-red-600">{error}</div>}
      </Card>
    </>
  )
}

function Dot({ ok }: { ok: boolean }) {
  return (
    <span className={cn('inline-flex items-center gap-2 text-xs font-medium', ok ? 'text-emerald-600' : 'text-red-600')}>
      <span className={cn('size-2 rounded-full', ok ? 'bg-emerald-500' : 'bg-red-500')} />
      {ok ? 'Healthy' : 'Down'}
    </span>
  )
}
