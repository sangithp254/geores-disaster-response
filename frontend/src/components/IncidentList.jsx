import { useState } from 'react'
import { AlertTriangle, CloudRain, Compass, MapPin, Waves, Wind } from 'lucide-react'

const HAZARD_FILTERS = ['All', 'Pipeline Runs', 'Urban Flooding', 'Cyclone', 'Heavy Rainfall']

const SEVERITY_STYLES = {
  Critical: 'border-red-500/40 bg-red-500/15 text-red-300',
  High: 'border-orange-500/40 bg-orange-500/15 text-orange-300',
  Moderate: 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300',
  Low: 'border-slate-500/40 bg-slate-500/15 text-slate-300',
}

function HazardIcon({ type }) {
  if (type === 'Cyclone') return <Wind className="h-4 w-4 text-orange-400" />
  if (type === 'Heavy Rainfall') return <CloudRain className="h-4 w-4 text-cyan-400" />
  return <Waves className="h-4 w-4 text-cyan-400" />
}

export default function IncidentList({
  incidents,
  selectedIncidentId = null,
  onSelectIncident,
}) {
  const [filter, setFilter] = useState('All')

  const filtered = incidents.filter((item) => {
    if (filter === 'All') return true
    if (filter === 'Pipeline Runs') return item.data_classification === 'AI_PIPELINE_ASSESSMENT'
    return item.hazard_type === filter
  })

  return (
    <section className="flex flex-col rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-orange-400" />
            <h2 className="text-base font-semibold text-white">
              Chennai Incident &amp; Pipeline Feed
            </h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Click any 5-agent incident to focus its pin on the Chennai map. Demo scenarios remain clearly separated.
          </p>
        </div>

        <span className="rounded-md border border-cyan-400/35 bg-cyan-500/10 px-2 py-1 text-[11px] font-semibold text-cyan-300 uppercase">
          Live + Demo Separation
        </span>
      </div>

      {/* Filter pills */}
      <div className="mt-4 flex flex-wrap gap-2">
        {HAZARD_FILTERS.map((hazard) => {
          const active = filter === hazard
          return (
            <button
              key={hazard}
              type="button"
              onClick={() => setFilter(hazard)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? 'border border-cyan-400/50 bg-cyan-500/15 text-cyan-300'
                  : 'border border-slate-700/70 bg-[#081022] text-slate-400 hover:text-white'
              }`}
            >
              {hazard}
            </button>
          )
        })}
      </div>

      {/* Incident Cards */}
      <div className="mt-4 space-y-3">
        {filtered.map((incident) => {
          const isPipeline = incident.data_classification === 'AI_PIPELINE_ASSESSMENT'
          const isSelected = isPipeline && selectedIncidentId === incident.id

          return (
            <article
              key={incident.id}
              onClick={() => {
                if (isPipeline && onSelectIncident) {
                  onSelectIncident(incident.id)
                }
              }}
              className={`rounded-lg border p-4 transition-colors ${
                isPipeline ? 'cursor-pointer' : ''
              } ${
                isSelected
                  ? 'border-cyan-300 bg-[#0c1d3d] ring-1 ring-cyan-400/40'
                  : isPipeline
                    ? 'border-cyan-500/40 bg-[#071226] hover:border-cyan-400/60'
                    : 'border-slate-700/70 bg-[#081022] hover:border-cyan-500/35'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-slate-700 bg-[#0d1933]">
                    <HazardIcon type={incident.hazard_type} />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] text-cyan-400">
                        {incident.id}
                      </span>
                      <span
                        className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                          isPipeline
                            ? 'border-cyan-400/40 bg-cyan-500/15 text-cyan-300'
                            : 'border-orange-400/25 bg-orange-500/10 text-orange-300'
                        }`}
                      >
                        {incident.data_classification}
                      </span>
                      {isPipeline && incident.priority_score !== undefined && (
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] font-bold text-orange-300">
                          Score: {incident.priority_score}/100
                        </span>
                      )}
                    </div>
                    <h3 className="mt-0.5 text-sm font-semibold text-white">
                      {incident.title}
                    </h3>
                  </div>
                </div>

                <span
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                    SEVERITY_STYLES[incident.severity] || SEVERITY_STYLES.Low
                  }`}
                >
                  {incident.severity}
                </span>
              </div>

              <p className="mt-2.5 text-xs leading-relaxed text-slate-300">
                {incident.summary}
              </p>

              {isPipeline ? (
                <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-400">
                  <span>
                    <strong className="text-slate-300">Zone:</strong> {incident.region}
                  </span>
                  <span className="inline-flex items-center gap-1 font-mono text-cyan-300">
                    <Compass className="h-3 w-3" />
                    {incident.coordinate_source}
                  </span>
                  <span className="inline-flex items-center gap-1 text-cyan-200">
                    <MapPin className="h-3 w-3 text-orange-400" />
                    Focus Map
                  </span>
                  <span className="ml-auto font-semibold text-orange-300">{incident.status}</span>
                </div>
              ) : (
                <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-400">
                  <span>
                    <strong className="text-slate-300">Zone:</strong> {incident.region}
                  </span>
                  <span>
                    <strong className="text-slate-300">Depth:</strong>{' '}
                    {incident.estimated_depth_m} m
                  </span>
                  <span>
                    <strong className="text-slate-300">Corridor:</strong>{' '}
                    {incident.affected_corridor_km} km
                  </span>
                  <span>
                    <strong className="text-slate-300">Temp:</strong>{' '}
                    {incident.ambient_temp_c} &deg;C
                  </span>
                  <span className="ml-auto text-cyan-300">{incident.status}</span>
                </div>
              )}
            </article>
          )
        })}

        {filtered.length === 0 && (
          <p className="rounded-lg border border-slate-800 bg-[#081022] p-4 text-center text-xs text-slate-400">
            No incidents match this filter yet.
          </p>
        )}
      </div>
    </section>
  )
}
