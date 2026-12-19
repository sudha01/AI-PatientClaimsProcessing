import type { Claim, ClaimResult, Extracted, Health, LogEntry } from './types'

export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://127.0.0.1:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, init)
  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = await response.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* keep status text */
    }
    throw new Error(detail)
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T)
}

export const api = {
  health: () => request<Health>('/health'),
  listClaims: () => request<Claim[]>('/claims'),
  getResult: (id: string) => request<ClaimResult>(`/claims/${id}/result`),
  getLogs: (id: string) => request<{ entries: LogEntry[] }>(`/claims/${id}/logs`),
  upload: (file: File) => {
    const body = new FormData()
    body.append('file', file)
    return request<{ document_id: string; status: string }>('/claims', { method: 'POST', body })
  },
  remove: (id: string) => request<void>(`/claims/${id}`, { method: 'DELETE' }),
  saveReview: (id: string, extracted: Extracted) =>
    request<ClaimResult>(`/claims/${id}/result`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(extracted),
    }),
  pdfUrl: (id: string) => `${API_URL}/claims/${id}/pdf`,
}
