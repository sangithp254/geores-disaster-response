import { Compass, Globe2, Layers, MapPin, Radar } from 'lucide-react'

export default function MapPlaceholder({ regionalContext, regions, selectedCity, onSelectCity }) {
  const activeRegion =
    regions.find((r) => r.city === selectedCity) ||
    regions[0] || {
      country: regionalContext.country,
      state: regionalContext.state,
      city: regionalContext.city,
      center_lat: regionalContext.center.lat,
      center_lon: regionalContext.center.lon,
      status: 'active_demo',
      notes: 'Primary demonstration region.',
    }

  return (
    <section className="flex flex-col rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-cyan-400" />
            <h2 className="text-base font-semibold text-white">
              Geospatial Operations Viewport
            </h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Default centre: Chennai, Tamil Nadu, India (WGS84). Interactive GIS layers will connect here.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {regions.map((reg) => {
            const isSelected = reg.city === activeRegion.city
            return (
              <button
                key={`${reg.state}-${reg.city}`}
                type="button"
                onClick={() => onSelectCity(reg.city)}
                className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  isSelected
                    ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-300'
                    : 'border-slate-700 bg-[#081022] text-slate-400 hover:text-white'
                }`}
              >
                {reg.city}, {reg.state === 'Tamil Nadu' ? 'TN' : reg.state}
                {reg.status === 'planned' ? ' (Planned)' : ''}
              </button>
            )
          })}
        </div>
      </div>

      {/* Tactical Map Canvas Placeholder */}
      <div className="bg-tactical-grid relative mt-4 flex min-h-72 flex-col justify-between overflow-hidden rounded-xl border border-cyan-500/25 bg-[#060d1c] p-4">
        {/* Top Overlay Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-2 rounded-md border border-cyan-500/30 bg-[#09142a]/90 px-3 py-1.5 text-xs text-cyan-200 backdrop-blur-xs">
            <Globe2 className="h-3.5 w-3.5 text-cyan-400" />
            <span>
              {activeRegion.country} &rarr; {activeRegion.state} &rarr;{' '}
              <strong className="text-white">{activeRegion.city}</strong>
            </span>
          </div>

          <div className="inline-flex items-center gap-2 rounded-md border border-slate-700/80 bg-[#09142a]/90 px-3 py-1.5 font-mono text-[11px] text-slate-300">
            <span>WGS84:</span>
            <span className="text-cyan-300">
              {activeRegion.center_lat.toFixed(4)}&deg; N, {activeRegion.center_lon.toFixed(4)}&deg; E
            </span>
          </div>
        </div>

        {/* Center Target Reticle */}
        <div className="my-6 flex flex-col items-center justify-center text-center">
          <div className="relative flex h-32 w-32 items-center justify-center rounded-full border border-cyan-400/30 bg-cyan-500/5">
            <div className="absolute inset-3 rounded-full border border-dashed border-orange-400/35" />
            <div className="flex flex-col items-center">
              <MapPin className="h-6 w-6 text-orange-400" />
              <span className="mt-1 text-xs font-semibold text-white">
                {activeRegion.city}
              </span>
              <span className="text-[10px] tracking-wider text-cyan-300 uppercase">
                {activeRegion.status === 'active_demo' ? 'Active Demo' : 'Planned Region'}
              </span>
            </div>
          </div>
          <p className="mt-3 max-w-md text-xs text-slate-400">
            {activeRegion.notes}
          </p>
        </div>

        {/* Bottom Map Scale & Honesty Disclaimer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-cyan-500/15 pt-3 text-[11px] text-slate-400">
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5 text-slate-300">
              <Layers className="h-3.5 w-3.5 text-cyan-400" />
              Planned Layers: ISRO Bhuvan / NRSC Flood Mask, IMD Radar
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1 font-mono text-cyan-300">
              <Radar className="h-3.5 w-3.5" />
              Scale: 0 — 10 — 25 km
            </span>
            <span className="rounded bg-slate-800/90 px-2 py-0.5 text-[10px] text-orange-300">
              Map Placeholder (No Fabricated Facilities)
            </span>
          </div>
        </div>
      </div>
    </section>
  )
}
