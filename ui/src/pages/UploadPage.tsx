import { CheckCircle2, FileUp, Loader2, Trash2, XCircle } from 'lucide-react'
import { useRef, useState, type DragEvent } from 'react'
import { Link } from 'react-router-dom'
import { useClaims } from '../components/claims-context'
import { StatusBadge } from '../components/shared'
import { Button, Card, CardHeader, Empty, PageHeader } from '../components/ui/kit'
import { api } from '../lib/api'
import { cn, formatDate, formatSize } from '../lib/utils'

interface Item {
  name: string
  state: 'uploading' | 'done' | 'error'
  message?: string
}

export default function UploadPage() {
  const { claims, refresh } = useClaims()
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const [items, setItems] = useState<Item[]>([])
  const [removing, setRemoving] = useState<string | null>(null)

  async function send(files: File[]) {
    for (const file of files) {
      setItems((prev) => [{ name: file.name, state: 'uploading' }, ...prev])
      let next: Item
      if (!file.name.toLowerCase().endsWith('.pdf')) {
        next = { name: file.name, state: 'error', message: 'Only PDF files are supported' }
      } else {
        try {
          await api.upload(file)
          next = { name: file.name, state: 'done' }
        } catch (e) {
          next = { name: file.name, state: 'error', message: e instanceof Error ? e.message : 'Upload failed' }
        }
      }
      setItems((prev) => prev.map((i) => (i.name === file.name && i.state === 'uploading' ? next : i)))
    }
    await refresh()
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setOver(false)
    void send(Array.from(e.dataTransfer.files))
  }

  async function remove(id: string, name: string) {
    if (!window.confirm(`Remove ${name}? This deletes the document and its results.`)) return
    setRemoving(id)
    try {
      await api.remove(id)
      await refresh()
    } finally {
      setRemoving(null)
    }
  }

  const recent = claims.slice(0, 8)

  return (
    <>
      <PageHeader title="Upload claims" subtitle="Drop patient claim PDFs (multi-page and scanned documents are supported via OCR)" />
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
        onClick={() => input.current?.click()}
        className={cn(
          'flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed bg-white px-6 py-14 text-center transition',
          over ? 'border-brand-500 bg-brand-50' : 'border-slate-300 hover:border-brand-500',
        )}
      >
        <div className="flex size-12 items-center justify-center rounded-full bg-brand-50 text-brand-600">
          <FileUp size={24} />
        </div>
        <p className="mt-3 text-sm font-medium">Drag and drop PDFs here, or click to browse</p>
        <p className="mt-1 text-xs text-muted">Synthetic data only. Do not upload real patient information.</p>
        <input
          ref={input}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          hidden
          onChange={(e) => {
            void send(Array.from(e.target.files ?? []))
            e.target.value = ''
          }}
        />
      </div>

      {items.length > 0 && (
        <Card className="mt-4">
          <CardHeader title="This session" />
          <ul className="divide-y divide-line">
            {items.map((i, idx) => (
              <li key={idx} className="flex items-center gap-3 px-5 py-2.5 text-sm">
                {i.state === 'uploading' && <Loader2 size={16} className="animate-spin text-brand-600" />}
                {i.state === 'done' && <CheckCircle2 size={16} className="text-emerald-600" />}
                {i.state === 'error' && <XCircle size={16} className="text-red-600" />}
                <span className="flex-1 truncate">{i.name}</span>
                <span className={cn('text-xs', i.state === 'error' ? 'text-red-600' : 'text-muted')}>
                  {i.state === 'uploading' ? 'Uploading...' : i.state === 'done' ? 'Queued for processing' : i.message}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card className="mt-4">
        <CardHeader title="Recent documents" action={<Link to="/documents" className="text-xs font-medium text-brand-600 hover:underline">View all</Link>} />
        {recent.length === 0 ? (
          <Empty>Nothing uploaded yet.</Empty>
        ) : (
          <ul className="divide-y divide-line">
            {recent.map((c) => (
              <li key={c.document_id} className="flex items-center gap-3 px-5 py-3 text-sm">
                <Link to={`/documents/${c.document_id}`} className="min-w-0 flex-1 truncate font-medium hover:text-brand-600">
                  {c.filename}
                </Link>
                <span className="hidden text-xs text-muted sm:block">
                  {formatSize(c.size_bytes)} - {formatDate(c.created_at)}
                </span>
                <StatusBadge status={c.status} />
                <Button variant="ghost" size="sm" disabled={removing === c.document_id} onClick={() => void remove(c.document_id, c.filename)} aria-label="Remove">
                  <Trash2 size={15} />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  )
}
