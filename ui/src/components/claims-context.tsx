import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api } from '../lib/api'
import type { Claim } from '../lib/types'

interface ClaimsState {
  claims: Claim[]
  loading: boolean
  error: string | null
  refresh: () => Promise<void>
}

const ClaimsContext = createContext<ClaimsState | null>(null)

export function ClaimsProvider({ children }: { children: ReactNode }) {
  const [claims, setClaims] = useState<Claim[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      setClaims(await api.listClaims())
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Cannot reach the claims API')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
    const timer = setInterval(() => void refresh(), 4000)
    return () => clearInterval(timer)
  }, [refresh])

  const value = useMemo(() => ({ claims, loading, error, refresh }), [claims, loading, error, refresh])
  return <ClaimsContext.Provider value={value}>{children}</ClaimsContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useClaims() {
  const ctx = useContext(ClaimsContext)
  if (!ctx) throw new Error('useClaims must be used inside ClaimsProvider')
  return ctx
}
