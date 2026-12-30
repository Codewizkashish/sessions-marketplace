import type { ReactNode } from 'react'
import type { Category } from '../types'

const range = (count: number) => Array.from({ length: count }, (_, index) => index)

/** One line pattern per category, used when a session has no photo. */
const ART: Record<Category, { ground: string; line: string; draw: ReactNode }> = {
  meditation: {
    ground: '#17352e', line: '#f0ab2a',
    draw: range(9).map((i) => <circle key={i} cx="200" cy="125" r={14 + i * 24} opacity={1 - i * 0.09} />),
  },
  yoga: {
    ground: '#f3c9a5', line: '#8f3d1f',
    draw: range(9).map((i) => <path key={i} d={`M${20 + i * 20} 250 A${180 - i * 20} ${180 - i * 20} 0 0 1 ${380 - i * 20} 250`} />),
  },
  breathwork: {
    ground: '#bcdde4', line: '#1c5468',
    draw: range(11).map((i) => {
      const y = 25 + i * 20
      const height = 34 * Math.sin(((i + 1) / 12) * Math.PI)
      return <path key={i} d={`M-10 ${y} q52 ${-height} 105 0 t105 0 t105 0 t105 0`} />
    }),
  },
  sound: {
    ground: '#4a2338', line: '#f2b8a0',
    draw: range(12).map((i) => <ellipse key={i} cx="95" cy="175" rx={18 + i * 30} ry={10 + i * 20} opacity={1 - i * 0.06} />),
  },
  wisdom: {
    ground: '#f0ab2a', line: '#17352e',
    draw: range(12).map((i) => <ellipse key={i} cx="200" cy="72" rx="24" ry="53" transform={`rotate(${i * 30} 200 125)`} />),
  },
}

export function SessionImage({ session, className = '' }: { session: { image_url: string; category: Category }; className?: string }) {
  if (session.image_url) {
    return <img src={session.image_url} alt="" loading="lazy" className={`object-cover ${className}`} />
  }
  const art = ART[session.category]
  return (
    <svg viewBox="0 0 400 250" preserveAspectRatio="xMidYMid slice" aria-hidden className={className} style={{ background: art.ground }}>
      <g fill="none" stroke={art.line} strokeWidth="2">{art.draw}</g>
    </svg>
  )
}
