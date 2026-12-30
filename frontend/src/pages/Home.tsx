import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { usePaged } from '../api'
import { useAuth } from '../auth'
import { SessionImage } from '../components/SessionImage'
import { Empty, ErrorNote, LoadMore, Loading } from '../components/ui'
import { CATEGORIES, formatDay, formatDuration, formatPrice, formatTime } from '../format'
import type { Session } from '../types'

function SessionCard({ session }: { session: Session }) {
  return (
    <li className="panel group relative flex flex-col overflow-hidden transition-colors hover:border-ink">
      <SessionImage session={session} className="aspect-[8/5] w-full" />
      <div className="flex flex-1 flex-col p-5">
        <p className="text-sm font-semibold text-pine">{formatDay(session.starts_at)}, {formatTime(session.starts_at)}</p>
        <h2 className="mt-1 text-xl leading-snug">
          <Link to={`/sessions/${session.id}`} className="after:absolute after:inset-0">{session.title}</Link>
        </h2>
        <p className="mt-1 text-muted">with {session.creator.name}</p>
        <div className="mt-auto flex items-baseline justify-between gap-3 pt-5">
          <span className="text-lg font-bold">{formatPrice(session.price)}</span>
          <span className="text-right text-sm text-muted">
            {formatDuration(session.duration_minutes)},{' '}
            {session.seats_left === 0 ? 'fully booked' : `${session.seats_left} ${session.seats_left === 1 ? 'seat' : 'seats'} left`}
          </span>
        </div>
      </div>
    </li>
  )
}

export function Home() {
  const { user, ready } = useAuth()
  const [params, setParams] = useSearchParams()
  const [text, setText] = useState(params.get('search') ?? '')
  const category = params.get('category') ?? ''

  function change(key: string, value: string) {
    setParams((old) => {
      if (value) old.set(key, value)
      else old.delete(key)
      return old
    }, { replace: true })
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      if (text.trim() !== (params.get('search') ?? '')) change('search', text.trim())
    }, 350)
    return () => clearTimeout(timer)
  }, [text])

  const query = usePaged<Session>(`/sessions/?${params}`)
  const filtered = params.size > 0

  return (
    <>
      <section className="mb-10 grid items-end gap-6 md:grid-cols-[1fr_auto]">
        <div>
          <h1 className="max-w-3xl text-4xl leading-[1.08] sm:text-6xl">Sit, stretch and breathe with a teacher, live.</h1>
          <p className="mt-4 max-w-xl text-lg text-muted">Small group sessions led by independent guides. Pick a time, book a seat, show up.</p>
        </div>
        {ready && !user && <Link to="/login" className="btn-accent text-lg">Sign in to book</Link>}
      </section>

      <section aria-label="Filter sessions" className="mb-8 grid gap-4">
        <div className="flex flex-wrap gap-3">
          <label className="relative min-w-56 flex-1">
            <span className="sr-only">Search sessions</span>
            <Search aria-hidden size={18} className="absolute top-3.5 left-3 text-muted" />
            <input type="search" className="field pl-10" placeholder="Search by title or teacher" value={text} onChange={(e) => setText(e.target.value)} />
          </label>
          <select aria-label="Price" className="field w-auto" value={params.get('price') ?? ''} onChange={(e) => change('price', e.target.value)}>
            <option value="">Any price</option><option value="free">Free</option><option value="paid">Paid</option>
          </select>
          <select aria-label="Sort by" className="field w-auto" value={params.get('sort') ?? ''} onChange={(e) => change('sort', e.target.value)}>
            <option value="">Soonest first</option><option value="price">Lowest price</option><option value="newest">Recently added</option>
          </select>
        </div>
        <div className="flex flex-wrap gap-2">
          {[{ value: '', label: 'All' }, ...CATEGORIES].map(({ value, label }) => (
            <button key={value} aria-pressed={category === value} onClick={() => change('category', value)}
              className={`min-h-11 rounded-full border px-4 font-semibold transition-colors ${category === value ? 'border-ink bg-ink text-white' : 'border-line bg-white hover:border-ink'}`}>
              {label}
            </button>
          ))}
        </div>
      </section>

      {query.isPending ? <Loading />
        : query.error && !query.items.length ? <ErrorNote error={query.error} retry={() => query.refetch()} />
        : query.items.length === 0 ? (
          <Empty title={filtered ? 'No sessions match' : 'No upcoming sessions yet'}>
            {filtered
              ? <button className="link" onClick={() => { setText(''); setParams({}, { replace: true }) }}>Clear search and filters</button>
              : <p>Check back soon, or create the first one from a creator account.</p>}
          </Empty>
        ) : (
          <>
            <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{query.items.map((s) => <SessionCard key={s.id} session={s} />)}</ul>
            <LoadMore query={query} />
          </>
        )}
    </>
  )
}
