import { Activity, CalendarRange, FileText, LayoutDashboard, ShieldAlert, ShieldCheck, Upload, Settings } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { cn } from '../lib/utils'
import { useClaims } from './claims-context'

const NAV = [
  { to: '/', label: 'At a glance', icon: LayoutDashboard, end: true },
  { to: '/upload', label: 'Upload', icon: Upload },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/milestones', label: 'Milestones', icon: CalendarRange },
  { to: '/risks', label: 'Risks', icon: ShieldAlert },
  { to: '/admin', label: 'Admin', icon: Settings },
]

export default function Layout() {
  const { error, claims } = useClaims()
  const review = claims.filter((c) => c.status === 'NEEDS_REVIEW').length

  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line bg-white">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <div className="flex size-9 items-center justify-center rounded-lg bg-brand-600 text-white">
            <ShieldCheck size={20} />
          </div>
          <div>
            <div className="text-sm font-semibold leading-tight">ClaimsIQ</div>
            <div className="text-[11px] text-muted">Patient claims console</div>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 px-3">
          <div className="eyebrow px-2 pb-1 pt-3">Workspace</div>
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                  isActive ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-50 hover:text-ink',
                )
              }
            >
              <Icon size={17} />
              <span className="flex-1">{label}</span>
              {to === '/documents' && review > 0 && (
                <span className="rounded-full bg-amber-100 px-1.5 text-[11px] font-semibold text-amber-700">{review}</span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-line px-5 py-4 text-[11px] text-muted">
          <div className="flex items-center gap-1.5">
            <Activity size={12} /> Synthetic demo data only
          </div>
        </div>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto">
        {error && (
          <div className="border-b border-red-200 bg-red-50 px-8 py-2 text-sm text-red-700">
            Cannot reach the claims API ({error}). Start the backend with scripts\start.ps1.
          </div>
        )}
        <div className="mx-auto max-w-7xl p-8">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
