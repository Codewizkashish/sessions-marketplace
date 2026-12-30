import { useRef, useState, type ReactNode } from 'react'
import { messageOf } from '../api'
import type { BookingStatus, PaymentStatus, Person } from '../types'

export function Loading() {
  return <p role="status" className="py-20 text-center text-muted">Loading…</p>
}

export function ErrorNote({ error, retry }: { error: unknown; retry?: () => void }) {
  if (!error) return null
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-danger/40 bg-danger/5 px-4 py-3 text-danger">
      <span>{messageOf(error)}</span>
      {retry && <button className="font-semibold underline underline-offset-4" onClick={retry}>Try again</button>}
    </div>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-[#a9bbb0] px-6 py-12 text-center">
      <p className="font-display text-xl font-semibold">{title}</p>
      {children && <div className="mx-auto mt-2 max-w-md text-muted">{children}</div>}
    </div>
  )
}

export function Avatar({ person, size = 36 }: { person: Person; size?: number }) {
  const [failed, setFailed] = useState('')
  const style = { width: size, height: size }
  if (person.avatar_url && failed !== person.avatar_url) {
    return (
      <img src={person.avatar_url} alt="" style={style} referrerPolicy="no-referrer"
        onError={() => setFailed(person.avatar_url)} className="shrink-0 rounded-full object-cover" />
    )
  }
  return (
    <span aria-hidden style={{ ...style, fontSize: size * 0.42 }}
      className="grid shrink-0 place-items-center rounded-full bg-pine font-semibold text-white">
      {person.name.charAt(0).toUpperCase()}
    </span>
  )
}

export function LoadMore({ query }: { query: { hasNextPage: boolean; isFetchingNextPage: boolean; fetchNextPage: () => unknown } }) {
  if (!query.hasNextPage) return null
  return (
    <div className="mt-8 text-center">
      <button className="btn-quiet" disabled={query.isFetchingNextPage} onClick={() => query.fetchNextPage()}>
        {query.isFetchingNextPage ? 'Loading…' : 'Load more'}
      </button>
    </div>
  )
}

const TONES = {
  good: 'bg-pine/10 text-pine',
  wait: 'bg-marigold/25 text-[#6b4700]',
  off: 'bg-ink/8 text-muted',
}

export function Badge({ tone, children }: { tone: keyof typeof TONES; children: ReactNode }) {
  return <span className={`inline-block rounded-md px-2 py-0.5 text-sm font-semibold whitespace-nowrap ${TONES[tone]}`}>{children}</span>
}

export function BookingBadge({ status, payment }: { status: BookingStatus; payment: PaymentStatus }) {
  if (status === 'confirmed') return <Badge tone="good">Confirmed</Badge>
  if (status === 'pending') return <Badge tone="wait">Awaiting payment</Badge>
  if (payment === 'refunded') return <Badge tone="off">Cancelled, refunded</Badge>
  if (payment === 'refund_pending') return <Badge tone="wait">Cancelled, refund on its way</Badge>
  return <Badge tone="off">Cancelled</Badge>
}

interface ConfirmProps {
  label: string
  title: string
  body: string
  confirmLabel: string
  onConfirm: () => Promise<unknown>
}

/** A button that asks before doing something that can't be undone. */
export function ConfirmButton({ label, title, body, confirmLabel, onConfirm }: ConfirmProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function run() {
    setBusy(true)
    setError(null)
    try {
      await onConfirm()
      dialog.current?.close()
    } catch (problem) {
      setError(problem)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <button type="button" className="btn-danger" onClick={() => { setError(null); dialog.current?.showModal() }}>{label}</button>
      <dialog ref={dialog} className="w-[min(28rem,calc(100vw-2rem))] rounded-2xl p-6 text-ink backdrop:bg-ink/50">
        <h2 className="text-xl">{title}</h2>
        <p className="mt-2 mb-5 text-muted">{body}</p>
        <ErrorNote error={error} />
        <div className="mt-5 flex flex-wrap justify-end gap-3">
          <button type="button" className="btn-quiet" onClick={() => dialog.current?.close()}>Go back</button>
          <button type="button" className="btn bg-danger text-white hover:bg-[#8c2e1f]" disabled={busy} onClick={run}>
            {busy ? 'Working…' : confirmLabel}
          </button>
        </div>
      </dialog>
    </>
  )
}
