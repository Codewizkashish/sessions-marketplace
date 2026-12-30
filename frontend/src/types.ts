export type Category = 'meditation' | 'yoga' | 'breathwork' | 'sound' | 'wisdom'

export interface Person { id: number; name: string; avatar_url: string }

export interface Me extends Person {
  email: string
  role: 'user' | 'creator'
  date_joined: string
}

export interface SessionSummary {
  id: number
  title: string
  category: Category
  image_url: string
  starts_at: string
  ends_at: string
  duration_minutes: number
  location: string
  status: 'draft' | 'published' | 'cancelled'
  creator: Person
}

export interface Session extends SessionSummary {
  description: string
  category_label: string
  price: string
  capacity: number
  seats_left: number
}

export interface SessionDetail extends Session {
  my_booking: { id: number; status: 'pending' | 'confirmed' } | null
  meeting_url: string
}

export interface CreatorSession extends Session { meeting_url: string; can_delete: boolean }

export type BookingStatus = 'pending' | 'confirmed' | 'cancelled'
export type PaymentStatus = 'not_required' | 'pending' | 'paid' | 'refund_pending' | 'refunded'

export interface Booking {
  id: number
  session: SessionSummary
  status: BookingStatus
  payment_status: PaymentStatus
  amount: string
  hold_expires_at: string | null
  created_at: string
  meeting_url: string
}

export interface AttendeeBooking {
  id: number
  session: number
  session_title: string
  attendee: Person
  attendee_email: string
  status: BookingStatus
  payment_status: PaymentStatus
  amount: string
  created_at: string
}

export interface Page<T> { count: number; next: string | null; results: T[] }
