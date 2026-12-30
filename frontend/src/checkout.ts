import { api } from './api'
import type { Booking, Me } from './types'

interface Checkout { key: string; order_id: string; amount: number; currency: string }
interface PaymentResult { razorpay_payment_id: string; razorpay_signature: string }

declare global {
  interface Window { Razorpay?: new (options: object) => { open: () => void } }
}

let script: Promise<void> | null = null

function loadRazorpay() {
  script ??= new Promise<void>((resolve, reject) => {
    const tag = document.createElement('script')
    tag.src = 'https://checkout.razorpay.com/v1/checkout.js'
    tag.onload = () => resolve()
    tag.onerror = () => { script = null; tag.remove(); reject(new Error('blocked')) }
    document.head.append(tag)
  })
  return script
}

/**
 * Book a session, opening Razorpay when it costs money. Resolves with the
 * booking: still "pending" if the person closed the payment window.
 */
export async function bookSession(sessionId: number, title: string, user: Me): Promise<Booking> {
  const { booking, checkout } = await api<{ booking: Booking; checkout: Checkout | null }>(
    '/bookings/', 'POST', { session: sessionId },
  )
  if (!checkout) return booking
  await loadRazorpay()
  const result = await new Promise<PaymentResult | null>((resolve) => {
    new window.Razorpay!({
      ...checkout,
      name: 'Sangam',
      description: title,
      prefill: { name: user.name, email: user.email },
      theme: { color: '#17352e' },
      handler: resolve,
      modal: { ondismiss: () => resolve(null) },
    }).open()
  })
  if (!result) return booking
  return api<Booking>(`/bookings/${booking.id}/verify-payment/`, 'POST', {
    razorpay_payment_id: result.razorpay_payment_id,
    razorpay_signature: result.razorpay_signature,
  })
}
