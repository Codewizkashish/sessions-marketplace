import { Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { Avatar } from './ui'

function Logo() {
  return (
    <Link to="/" className="flex items-center gap-2 font-display text-2xl font-bold tracking-tight">
      <svg viewBox="0 0 30 20" className="h-5 w-8" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden>
        <circle cx="10" cy="10" r="8" /><circle cx="20" cy="10" r="8" />
      </svg>
      Sangam
    </Link>
  )
}

export function Layout() {
  const { user, ready, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  const [signOutFailed, setSignOutFailed] = useState(false)
  const { pathname } = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    setOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])

  async function leave() {
    // Leave first: protected pages redirect to sign-in once the user is gone.
    navigate('/')
    try {
      await signOut()
      setSignOutFailed(false)
    } catch {
      setSignOutFailed(true)
    }
  }

  const item = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3 py-2.5 font-semibold hover:bg-white ${isActive ? 'underline decoration-marigold decoration-3 underline-offset-8' : ''}`

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 px-4 py-3 sm:px-6">
          <Logo />
          <button className="p-2.5 md:hidden" aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>
            {open ? <X aria-hidden /> : <Menu aria-hidden />}
            <span className="sr-only">Menu</span>
          </button>
          <nav id="menu" className={`${open ? 'flex' : 'hidden'} w-full flex-col gap-1 pt-3 md:flex md:w-auto md:flex-row md:items-center md:pt-0`}>
            <NavLink to="/" end className={item}>Sessions</NavLink>
            {user && <NavLink to="/dashboard" className={item}>My bookings</NavLink>}
            {user?.role === 'creator' && <NavLink to="/creator" className={item}>Creator studio</NavLink>}
            {user ? (
              <>
                <Link to="/dashboard?tab=profile" className="flex items-center gap-2 rounded-lg px-3 py-1.5 font-semibold hover:bg-white">
                  <Avatar person={user} size={32} /><span className="max-w-36 truncate">{user.name}</span>
                </Link>
                <button className="rounded-lg px-3 py-2.5 text-left font-semibold text-muted hover:bg-white" onClick={leave}>Sign out</button>
              </>
            ) : (
              ready && <Link to={`/login?next=${encodeURIComponent(pathname.startsWith('/login') ? '/' : pathname)}`} className="btn-primary">Sign in</Link>
            )}
          </nav>
        </div>
        {signOutFailed && <p role="alert" className="bg-danger px-4 py-2 text-center text-white">Signing out failed. Check your connection and try again.</p>}
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12"><Outlet /></main>
      <footer className="border-t border-line px-4 py-6 text-center text-muted">Times are shown in your local time zone.</footer>
    </div>
  )
}
