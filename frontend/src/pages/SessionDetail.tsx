import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ApiError, api } from '../api'
import { useAuth } from '../auth'
import { bookSession } from '../checkout'
import { SessionImage } from '../components/SessionImage'
import { Avatar, ErrorNote, Loading } from '../components/ui'
import { formatDay, formatDuration, formatPrice, formatTimeZone } from '../format'
import type { SessionDetail } from '../types'
import { NotFound } from './NotFound'

function BookingBox({ session }: { session: SessionDetail }) {
  const { user } = useAuth()
  const cache = useQueryClient()
  const booking = useMutation({
    mutationFn: () => bookSession(session.id, session.title, user!),
    onSettled: () => cache.invalidateQueries(),
  })

  if (session.my_booking?.status === 'confirmed') {
    return (
      <div className="rounded-xl bg-pine/10 p-4">
        <p className="font-display text-lg font-semibold">You're booked</p>
        {session.meeting_url && <a className="link mt-1 inline-block" href={session.meeting_url} target="_blank" rel="noreferrer">Open the meeting link</a>}
        <p className="mt-2"><Link className="link" to="/dashboard">See my bookings</Link></p>
      </div>
    )
  }
  if (session.status === 'cancelled') return <p className="font-semibold text-danger">This session has been cancelled.</p>
  if (new Date(session.starts_at) <= new Date()) return <p className="font-semibold">This session has already started, so booking is closed.</p>
  if (user?.id === session.creator.id) return <Link className="btn-quiet w-full" to={`/creator/sessions/${session.id}/edit`}>Edit your session</Link>

  const pending = session.my_booking?.status === 'pending'
  if (session.seats_left === 0 && !pending) return <button className="btn-primary w-full" disabled>Fully booked</button>
  if (!user) return <Link className="btn-accent w-full text-lg" to={`/login?next=/sessions/${session.id}`}>Sign in to book</Link>
  return (
    <div className="grid gap-3">
      <button className="btn-accent w-full text-lg" disabled={booking.isPending} onClick={() => booking.mutate()}>
        {booking.isPending ? 'Booking…' : pending ? 'Complete payment' : 'Book now'}
      </button>
      {pending && !booking.isPending && <p className="text-sm text-muted">Your seat is held for 15 minutes while you pay.</p>}
      <ErrorNote error={booking.error} />
    </div>
  )
}

export function SessionDetailPage() {
  const { id } = useParams()
  const { ready } = useAuth()
  const query = useQuery({
    queryKey: ['session', id],
    queryFn: () => api<SessionDetail>(`/sessions/${id}/`),
    enabled: ready,
  })
  if (query.isPending) return <Loading />
  if (query.error instanceof ApiError && query.error.status === 404) return <NotFound />
  if (!query.data) return <ErrorNote error={query.error} retry={() => query.refetch()} />
  const session = query.data

  const facts = [
    ['When', `${formatDay(session.starts_at)}, ${formatTimeZone(session.starts_at)}`],
    ['Length', formatDuration(session.duration_minutes)],
    ['Where', session.location],
    ['Seats', `${session.seats_left} of ${session.capacity} left`],
  ]
  return (
    <article className="grid items-start gap-8 lg:grid-cols-[1fr_22rem]">
      <div className="min-w-0">
        <SessionImage session={session} className="aspect-[2/1] w-full rounded-2xl" />
        <p className="mt-6"><Link className="link" to={`/?category=${session.category}`}>{session.category_label}</Link></p>
        <h1 className="mt-2 text-4xl leading-tight wrap-anywhere sm:text-5xl">{session.title}</h1>
        <p className="mt-4 flex items-center gap-3"><Avatar person={session.creator} />Led by {session.creator.name}</p>
        <p className="mt-6 max-w-[68ch] text-lg leading-relaxed wrap-anywhere whitespace-pre-line">{session.description}</p>
      </div>
      <aside className="panel p-6 lg:sticky lg:top-6">
        <p className="font-display text-3xl font-bold">{formatPrice(session.price)}</p>
        <dl className="my-5 grid gap-3 border-y border-line py-5">
          {facts.map(([term, value]) => (
            <div key={term} className="grid grid-cols-[4.5rem_1fr] gap-2"><dt className="text-muted">{term}</dt><dd className="font-semibold wrap-anywhere">{value}</dd></div>
          ))}
        </dl>
        <BookingBox session={session} />
      </aside>
    </article>
  )
}
