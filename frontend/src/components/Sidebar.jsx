import {
  Activity,
  AlertTriangle,
  Bot,
  Building2,
  Compass,
  ImageUp,
  LayoutDashboard,
  MapPin,
  ShieldAlert,
  X,
} from 'lucide-react'

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'pipeline', label: '5-Agent Pipeline', icon: Bot },
  { id: 'incidents', label: 'Incidents & Scenarios', icon: AlertTriangle },
  { id: 'map', label: 'Geospatial Map', icon: Compass },
  { id: 'imagery', label: 'Imagery & AI Pipeline', icon: ImageUp },
  { id: 'agencies', label: 'Indian Agency Feeds', icon: Building2 },
]

export default function Sidebar({
  activeTab,
  onSelectTab,
  backendStatus,
  mobileOpen,
  onCloseMobile,
}) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-cyan-500/20 bg-[#070f20] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div className="flex items-start justify-between border-b border-cyan-500/15 px-5 py-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-cyan-400/40 bg-cyan-500/10 text-cyan-400 shadow-[0_0_18px_rgba(34,211,238,0.18)]">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold tracking-wide text-white">GeoRes</h1>
                <span className="rounded bg-orange-500/15 px-1.5 py-0.5 text-[10px] font-semibold tracking-wider text-orange-300 uppercase border border-orange-400/30">
                  v0.1
                </span>
              </div>
              <p className="text-xs leading-snug text-slate-400">
                Geospatial Intelligence &amp; Disaster Response
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Regional Scope Card */}
        <div className="mx-4 mt-4 rounded-xl border border-cyan-500/20 bg-[#0c1730] p-3.5">
          <div className="flex items-center gap-2 text-[11px] font-semibold tracking-wider text-cyan-400 uppercase">
            <MapPin className="h-3.5 w-3.5" />
            <span>Active Region Scope</span>
          </div>
          <p className="mt-1.5 text-sm font-semibold text-white">
            India &rarr; Tamil Nadu &rarr; Chennai
          </p>
          <p className="mt-1 text-xs text-slate-400">
            WGS84: 13.0827&deg; N, 80.2707&deg; E
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <span className="rounded bg-cyan-500/10 px-2 py-0.5 text-[10px] font-medium text-cyan-300 border border-cyan-500/20">
              km / m / &deg;C
            </span>
            <span className="rounded bg-orange-500/10 px-2 py-0.5 text-[10px] font-medium text-orange-300 border border-orange-500/20">
              Demo Mode
            </span>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="mt-5 flex-1 space-y-1 px-3" aria-label="Main navigation">
          <p className="px-3 pb-1 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
            Command Modules
          </p>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const isActive = activeTab === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectTab(item.id)
                  onCloseMobile()
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                  isActive
                    ? 'border border-cyan-400/35 bg-cyan-500/15 text-cyan-300'
                    : 'border border-transparent text-slate-300 hover:bg-[#0e1b36] hover:text-white'
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive ? 'text-cyan-400' : 'text-slate-400'
                  }`}
                />
                <span>{item.label}</span>
              </button>
            )
          })}
        </nav>

        {/* Backend Status Footer */}
        <div className="border-t border-cyan-500/15 p-4">
          <div className="rounded-lg border border-slate-700/60 bg-[#0b152b] px-3 py-2.5">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-xs font-medium text-slate-300">
                <Activity className="h-3.5 w-3.5 text-cyan-400" />
                FastAPI Backend
              </span>
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                  backendStatus === 'online'
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                    : backendStatus === 'checking'
                      ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                      : 'bg-orange-500/15 text-orange-300 border border-orange-500/30'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    backendStatus === 'online'
                      ? 'bg-emerald-400'
                      : backendStatus === 'checking'
                        ? 'bg-cyan-400 animate-pulse'
                        : 'bg-orange-400'
                  }`}
                />
                {backendStatus === 'online'
                  ? 'Connected'
                  : backendStatus === 'checking'
                    ? 'Checking'
                    : 'Offline'}
              </span>
            </div>
            <p className="mt-1 text-[11px] text-slate-400">
              Expandable architecture: India states &amp; cities
            </p>
          </div>
        </div>
      </aside>
    </>
  )
}
