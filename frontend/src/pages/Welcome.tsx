import { useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { takeNext, useAuth } from '../auth'
import { ErrorNote } from '../components/ui'
import type { Me } from '../types'

export function Welcome() {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const creator = useMutation({
    mutationFn: () => api<Me>('/me/become-creator/', 'POST'),
    onSuccess: (me) => { setUser(me); navigate('/creator', { replace: true }) },
  })
  const option = 'panel p-6 text-left transition-colors hover:border-ink'
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-4xl">Welcome, {user?.name}</h1>
      <p className="mt-2 mb-8 text-lg text-muted">What brings you here?</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <button className={option} onClick={() => navigate(takeNext(), { replace: true })}>
          <span className="font-display text-xl font-semibold">I want to attend</span>
          <span className="mt-1 block text-muted">Browse sessions and book seats. You can start teaching later from your profile.</span>
        </button>
        <button className={option} disabled={creator.isPending} onClick={() => creator.mutate()}>
          <span className="font-display text-xl font-semibold">I want to teach</span>
          <span className="mt-1 block text-muted">Create and manage your own sessions. You can still book other teachers' sessions.</span>
        </button>
      </div>
      <div className="mt-4"><ErrorNote error={creator.error} /></div>
    </div>
  )
}
