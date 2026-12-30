import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api } from '../api'
import { ErrorNote, Loading } from '../components/ui'
import { CATEGORIES, toLocalInput } from '../format'
import type { CreatorSession } from '../types'

function Field({ label, hint, error, children }: { label: string; hint?: string; error?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block font-semibold">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-sm text-muted">{hint}</span>}
      {error && <span className="mt-1 block font-semibold text-danger">{error}</span>}
    </label>
  )
}

export function SessionForm() {
  const { id } = useParams()
  const query = useQuery({
    queryKey: ['creator-session', id],
    queryFn: () => api<CreatorSession>(`/creator/sessions/${id}/`),
    enabled: Boolean(id),
    // Always start from saved data, and never replace what is being typed.
    gcTime: 0, refetchOnWindowFocus: false,
  })
  if (id && query.isPending) return <Loading />
  if (id && !query.data) return <ErrorNote error={query.error} retry={() => query.refetch()} />
  return <Form key={id ?? 'new'} session={query.data} />
}

function Form({ session }: { session?: CreatorSession }) {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const [preview, setPreview] = useState(session?.image_url ?? '')
  const save = useMutation({
    mutationFn: (form: object) =>
      api<CreatorSession>(session ? `/creator/sessions/${session.id}/` : '/creator/sessions/', session ? 'PATCH' : 'POST', form),
    onSuccess: () => { cache.invalidateQueries(); navigate('/creator') },
  })
  const errors = save.error instanceof ApiError ? save.error.fields : {}

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null
    form.set('status', submitter?.value || 'published')
    form.set('starts_at', new Date(String(form.get('starts_at'))).toISOString())
    const image = form.get('image')
    // Leaving the file input empty keeps the current photo.
    const hasImage = image instanceof File && image.size > 0
    if (!hasImage) form.delete('image')
    // Sent as JSON without a photo, so it doesn't count towards the upload limit.
    save.mutate(hasImage ? form : Object.fromEntries(form))
  }

  const live = session?.status === 'published'
  return (
    <form className="mx-auto max-w-2xl" onSubmit={submit}>
      <h1 className="text-4xl">{session ? 'Edit session' : 'New session'}</h1>
      <div className="panel my-6 grid gap-5 p-6">
        <Field label="Title" error={errors.title}><input name="title" className="field" required maxLength={140} defaultValue={session?.title} /></Field>
        <Field label="Description" hint="What happens, who it's for, and what to bring." error={errors.description}>
          <textarea name="description" className="field" rows={6} required maxLength={5000} defaultValue={session?.description} />
        </Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Category" error={errors.category}>
            <select name="category" className="field" defaultValue={session?.category ?? 'meditation'}>{CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}</select>
          </Field>
          <Field label="Price in rupees" hint="Enter 0 for a free session." error={errors.price}>
            <input name="price" type="number" className="field" required min={0} max={500000} step="0.01" defaultValue={session ? Number(session.price) : 0} />
          </Field>
          <Field label="Starts at" hint="In your local time zone." error={errors.starts_at}>
            <input name="starts_at" type="datetime-local" className="field" required defaultValue={session && toLocalInput(session.starts_at)} />
          </Field>
          <Field label="Length in minutes" error={errors.duration_minutes}>
            <input name="duration_minutes" type="number" className="field" required min={10} max={1440} defaultValue={session?.duration_minutes ?? 60} />
          </Field>
          <Field label="Seats" error={errors.capacity}>
            <input name="capacity" type="number" className="field" required min={1} max={1000} defaultValue={session?.capacity ?? 20} />
          </Field>
          <Field label="Location" hint="“Online”, or a public address." error={errors.location}>
            <input name="location" className="field" required maxLength={200} defaultValue={session?.location ?? 'Online'} />
          </Field>
        </div>
        <Field label="Meeting link (optional)" hint="Only people who have booked can see this." error={errors.meeting_url}>
          <input name="meeting_url" type="url" className="field" maxLength={500} placeholder="https://" defaultValue={session?.meeting_url} />
        </Field>
        <Field label="Photo (optional)" hint="JPEG, PNG or WebP, up to 5 MB. Without one we draw a pattern for the category." error={errors.image}>
          {preview && <img src={preview} alt="Chosen photo" className="mb-3 aspect-[2/1] w-full rounded-lg object-cover" />}
          <input name="image" type="file" accept="image/jpeg,image/png,image/webp" className="block w-full text-sm file:mr-3 file:min-h-11 file:rounded-lg file:border file:border-line file:bg-white file:px-3 file:font-semibold"
            onChange={(e) => { const file = e.target.files?.[0]; setPreview(file ? URL.createObjectURL(file) : session?.image_url ?? '') }} />
        </Field>
      </div>
      <ErrorNote error={save.error} />
      {errors.status && <p className="mt-2 text-danger">{errors.status}</p>}
      <div className="mt-5 flex flex-wrap gap-3">
        <button className="btn-accent" value="published" disabled={save.isPending}>{save.isPending ? 'Saving…' : live ? 'Save changes' : 'Publish session'}</button>
        <button className="btn-quiet" value="draft" disabled={save.isPending}>{live ? 'Unpublish to draft' : 'Save as draft'}</button>
        <Link className="btn px-4 text-muted hover:text-ink" to="/creator">Cancel</Link>
      </div>
    </form>
  )
}
