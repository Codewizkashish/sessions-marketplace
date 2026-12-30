import type { Category } from './types'

const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2, minimumFractionDigits: 0 })
const day = new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
const time = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })
const zone = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit', timeZoneName: 'short' })

export const formatPrice = (value: string) => (Number(value) === 0 ? 'Free' : inr.format(Number(value)))
export const formatMoney = (value: string) => inr.format(Number(value))
export const formatDay = (iso: string) => day.format(new Date(iso))
export const formatTime = (iso: string) => time.format(new Date(iso))
export const formatTimeZone = (iso: string) => zone.format(new Date(iso))

export function formatDuration(minutes: number) {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return [hours && `${hours} hr`, rest && `${rest} min`].filter(Boolean).join(' ')
}

/** ISO string to the local value a datetime-local input expects. */
export function toLocalInput(iso: string) {
  const date = new Date(iso)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export const CATEGORIES: { value: Category; label: string }[] = [
  { value: 'meditation', label: 'Meditation' },
  { value: 'yoga', label: 'Yoga' },
  { value: 'breathwork', label: 'Breathwork' },
  { value: 'sound', label: 'Sound healing' },
  { value: 'wisdom', label: 'Wisdom talks' },
]
