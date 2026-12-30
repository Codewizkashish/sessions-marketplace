import { useMutation, useQuery } from '@tanstack/react-query'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { api, type AuthResult } from '../api'
import { rememberNext, takeNext, useAuth } from '../auth'
import { ErrorNote, Loading } from '../components/ui'

interface AuthConfig { providers: ('google' | 'github')[]; demo_login: boolean }

const LOGOS = {
  google: <><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5a5.500 5.500 0 0 1-2.400 3.600v3h3.900c2.200-2.100 3.500-5.100 3.500-8.800z" /><path fill="#34A853" d="M12 24c3.200 0 6-1.100 8-2.900l-3.900-3c-1.100.7-2.500 1.200-4.100 1.200-3.100 0-5.800-2.100-6.700-5H1.300v3.100A12 12 0 0 0 12 24z" /><path fill="#FBBC05" d="M5.300 14.300a7.200 7.200 0 0 1 0-4.600V6.600h-4a12 12 0 0 0 0 10.800l4-3.100z" /><path fill="#EA4335" d="M12 4.800c1.800 0 3.300.6 4.600 1.800L20 3.100A12 12 0 0 0 1.300 6.600l4 3.100c.9-2.900 3.600-4.900 6.700-4.900z" /></>,
  github: <path fill="currentColor" d="M12 .5a11.500 11.500 0 0 0-3.600 22.400c.6.100.8-.3.8-.6v-2c-3.200.7-3.900-1.500-3.900-1.500-.5-1.300-1.300-1.700-1.300-1.700-1-.7.100-.7.100-.7 1.200.1 1.800 1.200 1.800 1.200 1 1.800 2.700 1.300 3.400 1 .1-.8.400-1.300.7-1.600-2.600-.3-5.300-1.300-5.300-5.700 0-1.300.5-2.300 1.200-3.100-.1-.3-.5-1.500.1-3.100 0 0 1-.3 3.200 1.200a11 11 0 0 1 5.800 0C17.200 4.800 18.200 5.100 18.200 5.100c.6 1.600.2 2.800.1 3.100.8.8 1.200 1.900 1.200 3.100 0 4.500-2.700 5.400-5.300 5.700.4.400.8 1.100.8 2.200v3.100c0 .3.200.7.8.6A11.500 11.500 0 0 0 12 .5z" />,
}

export function Login() {
  const { user, ready, signIn } = useAuth()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const next = params.get('next')
  const config = useQuery({ queryKey: ['auth-config'], queryFn: () => api<AuthConfig>('/auth/config/') })

  const oauth = useMutation({
    mutationFn: (provider: string) => api<{ authorize_url: string }>(`/auth/oauth/${provider}/start/`, 'POST'),
    onSuccess: ({ authorize_url }) => {
      rememberNext(next)
      window.location.assign(authorize_url)
    },
  })
  const demo = useMutation({
    mutationFn: (role: string) => api<AuthResult>('/auth/demo/', 'POST', { role }),
    onSuccess: (result) => {
      rememberNext(next)
      const target = takeNext()
      signIn(result)
      navigate(target, { replace: true })
    },
  })

  if (!ready || config.isPending) return <Loading />
  if (user && !demo.isSuccess) return <Navigate to="/dashboard" replace />
  const busy = oauth.isPending || oauth.isSuccess || demo.isPending

  return (
    <div className="panel mx-auto max-w-md p-8">
      <h1 className="text-3xl">Sign in to Sangam</h1>
      <p className="mt-2 mb-6 text-muted">New here? Signing in creates your account.</p>
      <div className="grid gap-3">
        <ErrorNote error={config.error} retry={() => config.refetch()} />
        {config.data?.providers.map((provider) => (
          <button key={provider} className="btn-quiet" disabled={busy} onClick={() => oauth.mutate(provider)}>
            <svg viewBox="0 0 24 24" className="size-5" aria-hidden>{LOGOS[provider]}</svg>
            Continue with {provider === 'google' ? 'Google' : 'GitHub'}
          </button>
        ))}
        {config.data?.providers.length === 0 && (
          <p className="rounded-lg bg-marigold/20 p-4">Google and GitHub sign-in aren't set up yet. Add their keys to <code>.env</code>; the README shows how.</p>
        )}
        <ErrorNote error={oauth.error ?? demo.error} />
      </div>
      {config.data?.demo_login && (
        <div className="mt-6 border-t border-line pt-6">
          <p className="mb-3 text-muted">Demo accounts, for local testing only:</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <button className="btn-primary" disabled={busy} onClick={() => demo.mutate('user')}>Demo user</button>
            <button className="btn-primary" disabled={busy} onClick={() => demo.mutate('creator')}>Demo creator</button>
          </div>
        </div>
      )}
    </div>
  )
}
