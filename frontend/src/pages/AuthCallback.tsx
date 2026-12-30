import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ApiError, api, type AuthResult } from '../api'
import { takeNext, useAuth } from '../auth'
import { ErrorNote, Loading } from '../components/ui'

/** Google or GitHub sends people back here with a one-time code. */
export function AuthCallback() {
  const { provider } = useParams()
  const [params] = useSearchParams()
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<unknown>(null)
  const started = useRef(false)

  useEffect(() => {
    // The code works once, so StrictMode's second effect run must not resend it.
    if (started.current) return
    started.current = true
    if (params.get('error')) {
      setError(new ApiError(400, 'Sign-in was cancelled.'))
      return
    }
    api<AuthResult>(`/auth/oauth/${provider}/callback/`, 'POST', { code: params.get('code'), state: params.get('state') })
      .then((result) => {
        signIn(result)
        navigate(result.is_new ? '/welcome' : takeNext(), { replace: true })
      })
      .catch(setError)
  }, [])

  if (!error) return <Loading />
  return (
    <div className="mx-auto grid max-w-md gap-5">
      <h1 className="text-3xl">We couldn't sign you in</h1>
      <ErrorNote error={error} />
      <Link className="btn-primary" to="/login">Back to sign in</Link>
    </div>
  )
}
