import { useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { ApiError, api, refreshSession, setAccessToken, setSignedOutHandler, type AuthResult } from './api'
import { Loading } from './components/ui'
import type { Me } from './types'

interface AuthState {
  user: Me | null
  ready: boolean
  setUser: (user: Me) => void
  signIn: (result: AuthResult) => void
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthState>(null!)
export const useAuth = () => useContext(AuthContext)

// Not a secret: it only saves first-time visitors a pointless refresh call.
const HINT = 'has_session'
const NEXT = 'after_login'

export function rememberNext(path: string | null) {
  // Local paths only, so a crafted link can't send people to another site.
  if (path && /^\/(?![/\\])/.test(path)) sessionStorage.setItem(NEXT, path)
  else sessionStorage.removeItem(NEXT)
}

export function takeNext() {
  const path = sessionStorage.getItem(NEXT) ?? '/'
  sessionStorage.removeItem(NEXT)
  return path
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null)
  const [ready, setReady] = useState(() => !localStorage.getItem(HINT))
  const cache = useQueryClient()

  const clear = useCallback(() => {
    localStorage.removeItem(HINT)
    setAccessToken(null)
    setUser(null)
    cache.clear()
  }, [cache])

  useEffect(() => {
    setSignedOutHandler(clear)
    if (!localStorage.getItem(HINT)) return
    refreshSession()
      .then((result) => setUser(result.user))
      .catch((error) => { if (error instanceof ApiError && error.status === 401) clear() })
      .finally(() => setReady(true))
  }, [clear])

  const value = useMemo<AuthState>(() => ({
    user,
    ready,
    setUser,
    signIn(result) {
      localStorage.setItem(HINT, '1')
      setAccessToken(result.access)
      cache.clear()
      setUser(result.user)
    },
    async signOut() {
      await api('/auth/logout/', 'POST')
      clear()
    },
  }), [user, ready, cache, clear])

  return <AuthContext value={value}>{children}</AuthContext>
}

export function RequireAuth({ creator = false, children }: { creator?: boolean; children: ReactNode }) {
  const { user, ready } = useAuth()
  const location = useLocation()
  if (!ready) return <Loading />
  if (!user) {
    const next = encodeURIComponent(location.pathname + location.search)
    return <Navigate to={`/login?next=${next}`} replace />
  }
  if (creator && user.role !== 'creator') return <Navigate to="/dashboard?tab=profile" replace />
  return children
}
