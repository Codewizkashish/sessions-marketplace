import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, usePaged } from '../api'
import { Badge, BookingBadge, ConfirmButton, Empty, ErrorNote, LoadMore, Loading } from '../components/ui'
import { formatDay, formatMoney, formatPrice, formatTime } from '../format'
import type { AttendeeBooking, CreatorSession } from '../types'

interface Stats { upcoming_sessions: number; confirmed_bookings: number; attendees: number; revenue: string }

function StatusBadge({ session }: { session: CreatorSession }) {
  if (session.status === 'cancelled') return <Badge tone="off">Cancelled</Badge>
  if (new Date(session.ends_at) <= new Date()) return <Badge tone="off">Ended</Badge>
  if (session.status === 'draft') return <Badge tone="wait">Draft</Badge>
  return <Badge tone="good">Published</Badge>
}

function SessionRow({ session, onViewBookings }: { session: CreatorSession; onViewBookings: () => void }) {
  const cache = useQueryClient()
  const booked = session.capacity - session.seats_left
  const editable = session.status !== 'cancelled' && new Date(session.starts_at) > new Date()

  async function act(path: string, method: string) {
    await api(`/creator/sessions/${session.id}/${path}`, method)
    cache.invalidateQueries()
  }

  return (
    <li className="flex flex-wrap items-center justify-between gap-4 p-5">
      <div className="min-w-0 flex-1 basis-72">
        <StatusBadge session={session} />
        <h3 className="mt-1 text-lg wrap-anywhere">
          {session.status === 'draft' ? session.title : <Link className="hover:underline" to={`/sessions/${session.id}`}>{session.title}</Link>}
        </h3>
        <p className="text-muted">{formatDay(session.starts_at)}, {formatTime(session.starts_at)}, {formatPrice(session.price)}, {booked} of {session.capacity} booked</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <button className="btn-quiet" onClick={onViewBookings}>Bookings</button>
        {editable && <Link className="btn-quiet" to={`/creator/sessions/${session.id}/edit`}>Edit</Link>}
        {!session.can_delete
          ? editable && <ConfirmButton label="Cancel" title="Cancel this session?" confirmLabel="Cancel session" onConfirm={() => act('cancel/', 'POST')}
              body={booked ? `Booked seats: ${booked}. All of them will be cancelled, and anyone who paid will be refunded.` : 'It will be removed from the catalog.'} />
          : <ConfirmButton label="Delete" title="Delete this session?" confirmLabel="Delete session" onConfirm={() => act('', 'DELETE')}
              body="It will be removed from the catalog for good." />}
      </div>
    </li>
  )
}

function Bookings({ session, sessions, onChange }: { session: string; sessions: CreatorSession[]; onChange: (id: string) => void }) {
  const query = usePaged<AttendeeBooking>(`/creator/bookings/${session && `?session=${session}`}`)
  return (
    <section id="bookings" className="mt-12 scroll-mt-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl">Bookings</h2>
        <select aria-label="Show bookings for" className="field w-auto max-w-full" value={session} onChange={(e) => onChange(e.target.value)}>
          <option value="">All sessions</option>
          {sessions.map((s) => <option key={s.id} value={s.id}>{s.title}, {formatDay(s.starts_at)}</option>)}
        </select>
      </div>
      {query.isPending ? <Loading />
        : query.error && !query.items.length ? <ErrorNote error={query.error} retry={() => query.refetch()} />
        : !query.items.length ? <Empty title="No bookings yet"><p>People who book will be listed here.</p></Empty>
        : (
          <>
            <div className="panel overflow-x-auto">
              <table className="w-full min-w-[44rem] text-left">
                <thead className="border-b border-line text-sm text-muted"><tr>{['Attendee', 'Session', 'Booked on', 'Amount', 'Status'].map((h) => <th key={h} className="px-5 py-3 font-semibold">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-line">
                  {query.items.map((b) => (
                    <tr key={b.id}>
                      <td className="px-5 py-3"><span className="font-semibold">{b.attendee.name}</span><br /><a className="text-sm text-muted hover:underline" href={`mailto:${b.attendee_email}`}>{b.attendee_email}</a></td>
                      <td className="px-5 py-3">{b.session_title}</td>
                      <td className="px-5 py-3 whitespace-nowrap">{formatDay(b.created_at)}</td>
                      <td className="px-5 py-3 tabular-nums">{formatPrice(b.amount)}</td>
                      <td className="px-5 py-3"><BookingBadge status={b.status} payment={b.payment_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <LoadMore query={query} />
          </>
        )}
    </section>
  )
}

export function CreatorDashboard() {
  const stats = useQuery({ queryKey: ['creator-stats'], queryFn: () => api<Stats>('/creator/stats/') })
  const sessions = usePaged<CreatorSession>('/creator/sessions/')
  const [selected, setSelected] = useState('')

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-4xl">Creator studio</h1>
        <Link className="btn-accent" to="/creator/sessions/new"><Plus aria-hidden size={18} />New session</Link>
      </div>
      <dl className="panel my-8 grid grid-cols-2 gap-6 p-6 lg:grid-cols-4">
        {[['Upcoming sessions', stats.data?.upcoming_sessions], ['Confirmed bookings', stats.data?.confirmed_bookings],
          ['People booked', stats.data?.attendees], ['Revenue', stats.data && formatMoney(stats.data.revenue)]].map(([label, value]) => (
          <div key={label}><dt className="text-muted">{label}</dt><dd className="font-display text-3xl font-bold">{value ?? '–'}</dd></div>
        ))}
      </dl>
      <h2 className="mb-4 text-2xl">Your sessions</h2>
      {sessions.isPending ? <Loading />
        : sessions.error && !sessions.items.length ? <ErrorNote error={sessions.error} retry={() => sessions.refetch()} />
        : !sessions.items.length ? <Empty title="You haven't created a session yet"><Link className="link" to="/creator/sessions/new">Create your first session</Link></Empty>
        : (
          <>
            <ul className="panel divide-y divide-line">
              {sessions.items.map((s) => <SessionRow key={s.id} session={s} onViewBookings={() => { setSelected(String(s.id)); document.getElementById('bookings')?.scrollIntoView({ behavior: 'smooth' }) }} />)}
            </ul>
            <LoadMore query={sessions} />
          </>
        )}
      <Bookings session={selected} sessions={sessions.items} onChange={setSelected} />
    </>
  )
}
