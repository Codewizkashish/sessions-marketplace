import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError, api, usePaged } from '../api'
import { useAuth } from '../auth'
import { bookSession } from '../checkout'
import { SessionImage } from '../components/SessionImage'
import { Avatar, BookingBadge, ConfirmButton, Empty, ErrorNote, LoadMore, Loading } from '../components/ui'
import { formatDay, formatMoney, formatTime } from '../format'
import type { Booking, Me } from '../types'

const TABS = [['active', 'Active bookings'], ['past', 'Past bookings'], ['profile', 'Profile']]

function BookingRow({ booking }: { booking: Booking }) {
  const { user } = useAuth()
  const cache = useQueryClient()
  const { session } = booking
  const pay = useMutation({
    mutationFn: () => bookSession(session.id, session.title, user!),
    onSettled: () => cache.invalidateQueries(),
  })
  const upcoming = new Date(session.starts_at) > new Date()
  const paid = Number(booking.amount) > 0

  async function cancel() {
    await api(`/bookings/${booking.id}/cancel/`, 'POST')
    cache.invalidateQueries()
  }

  return (
    <li className="panel grid gap-4 p-4 sm:grid-cols-[9rem_1fr_auto] sm:items-center">
      <SessionImage session={session} className="hidden aspect-[8/5] w-full rounded-lg sm:block" />
      <div className="min-w-0">
        <BookingBadge status={booking.status} payment={booking.payment_status} />
        <h2 className="mt-1 text-xl wrap-anywhere"><Link className="hover:underline" to={`/sessions/${session.id}`}>{session.title}</Link></h2>
        <p className="text-muted">
          {formatDay(session.starts_at)}, {formatTime(session.starts_at)} with {session.creator.name}{paid && `, ${formatMoney(booking.amount)}`}
        </p>
        <div className="mt-1"><ErrorNote error={pay.error} /></div>
      </div>
      {booking.status !== 'cancelled' && (
        <div className="flex flex-wrap gap-2 sm:flex-col">
          {booking.status === 'pending' && <button className="btn-accent" disabled={pay.isPending} onClick={() => pay.mutate()}>Complete payment</button>}
          {booking.meeting_url && new Date(session.ends_at) > new Date() && <a className="btn-primary" href={booking.meeting_url} target="_blank" rel="noreferrer">Join</a>}
          {upcoming && (
            <ConfirmButton label="Cancel booking" title="Cancel this booking?" confirmLabel="Cancel booking" onConfirm={cancel}
              body={booking.payment_status === 'paid' ? `Your seat will be released and ${formatMoney(booking.amount)} refunded.` : 'Your seat will be released to someone else.'} />
          )}
        </div>
      )}
    </li>
  )
}

function BookingList({ when }: { when: string }) {
  const query = usePaged<Booking>(`/bookings/?when=${when}`)
  if (query.isPending) return <Loading />
  if (query.error && !query.items.length) return <ErrorNote error={query.error} retry={() => query.refetch()} />
  if (!query.items.length) {
    return when === 'active'
      ? <Empty title="Nothing booked yet"><Link className="link" to="/">Find a session</Link></Empty>
      : <Empty title="No past bookings"><p>Sessions you've attended or cancelled will show up here.</p></Empty>
  }
  return <><ul className="grid gap-4">{query.items.map((b) => <BookingRow key={b.id} booking={b} />)}</ul><LoadMore query={query} /></>
}

function Profile() {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState(user!.name)
  const [file, setFile] = useState<File | null>(null)
  const save = useMutation({
    mutationFn: () => {
      if (!file) return api<Me>('/me/', 'PATCH', { name })
      const form = new FormData()
      form.set('name', name)
      form.set('avatar', file)
      return api<Me>('/me/', 'PATCH', form)
    },
    onSuccess: (me) => { setUser(me); setFile(null) },
  })
  const upgrade = useMutation({
    mutationFn: () => api<Me>('/me/become-creator/', 'POST'),
    onSuccess: (me) => { setUser(me); navigate('/creator') },
  })
  const fields = save.error instanceof ApiError ? save.error.fields : {}

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
      <form className="panel grid gap-5 p-6" onSubmit={submit}>
        <div className="flex items-center gap-4">
          <Avatar person={user!} size={72} />
          <label className="min-w-0 flex-1">
            <span className="font-semibold">Photo</span>
            <input key={user!.avatar_url} type="file" accept="image/jpeg,image/png,image/webp" className="mt-1 block w-full text-sm file:mr-3 file:min-h-11 file:rounded-lg file:border file:border-line file:bg-white file:px-3 file:font-semibold"
              onChange={(e) => { save.reset(); setFile(e.target.files?.[0] ?? null) }} />
            <span className="text-sm text-muted">JPEG, PNG or WebP, up to 5 MB</span>
            {fields.avatar && <span className="block text-danger">{fields.avatar}</span>}
          </label>
        </div>
        <label><span className="mb-1 block font-semibold">Name</span>
          <input className="field" required maxLength={120} value={name} onChange={(e) => { save.reset(); setName(e.target.value) }} />
          {fields.name && <span className="text-danger">{fields.name}</span>}
        </label>
        <div><p className="font-semibold">Email</p><p className="text-muted wrap-anywhere">{user!.email}</p></div>
        <ErrorNote error={save.error} />
        <div className="flex items-center gap-4">
          <button className="btn-primary" disabled={save.isPending}>{save.isPending ? 'Saving…' : 'Save changes'}</button>
          {save.isSuccess && <span role="status" className="font-semibold text-pine">Saved</span>}
        </div>
      </form>
      <section className="panel p-6">
        <h2 className="text-xl">{user!.role === 'creator' ? 'Creator account' : 'Teach on Sangam'}</h2>
        {user!.role === 'creator'
          ? <><p className="mt-2 mb-4 text-muted">You can create sessions and see who has booked them.</p><Link className="btn-quiet" to="/creator">Open creator studio</Link></>
          : <><p className="mt-2 mb-4 text-muted">Switch to a creator account to publish your own sessions. You'll keep your bookings.</p>
            <button className="btn-accent" disabled={upgrade.isPending} onClick={() => upgrade.mutate()}>Become a creator</button>
            <div className="mt-3"><ErrorNote error={upgrade.error} /></div></>}
      </section>
    </div>
  )
}

export function Dashboard() {
  const [params, setParams] = useSearchParams()
  const tab = TABS.find(([key]) => key === params.get('tab'))?.[0] ?? 'active'
  return (
    <>
      <h1 className="text-4xl">Your dashboard</h1>
      <nav aria-label="Dashboard sections" className="my-6 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map(([key, label]) => (
          <button key={key} aria-current={tab === key ? 'page' : undefined} onClick={() => setParams({ tab: key })}
            className={`min-h-11 border-b-3 px-3 font-semibold whitespace-nowrap ${tab === key ? 'border-marigold' : 'border-transparent text-muted hover:text-ink'}`}>{label}</button>
        ))}
      </nav>
      {tab === 'profile' ? <Profile /> : <BookingList key={tab} when={tab} />}
    </>
  )
}
