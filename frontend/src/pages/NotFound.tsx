import { Link } from 'react-router-dom'

export function NotFound() {
  return (
    <div className="py-16 text-center">
      <h1 className="text-4xl">Page not found</h1>
      <p className="mt-3 mb-6 text-muted">The link may be old, or the session may have been removed.</p>
      <Link className="btn-primary" to="/">Browse sessions</Link>
    </div>
  )
}
