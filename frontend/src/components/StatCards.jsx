import { CloudRain, Compass, Thermometer, Waves } from 'lucide-react'

const ICON_MAP = {
  'demo-scenarios': Waves,
  'priority-radius': Compass,
  'peak-inundation': CloudRain,
  'ambient-temp': Thermometer,
}

export default function StatCards({ stats }) {
  return (
    <section aria-labelledby="stats-heading">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2
          id="stats-heading"
          className="text-sm font-semibold tracking-wider text-slate-300 uppercase"
        >
          Disaster Statistics &amp; Regional Telemetry
        </h2>
        <span className="rounded-full border border-orange-400/35 bg-orange-500/10 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-orange-300 uppercase">
          Demonstration Data Only
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat, idx) => {
          const Icon = ICON_MAP[stat.id] || Waves
          const isOrangeAccent = idx % 2 === 1
          return (
            <div
              key={stat.id}
              className="rounded-xl border border-cyan-500/20 bg-[#0b152c] p-4 shadow-lg transition-colors hover:border-cyan-400/40"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-medium text-slate-400">{stat.label}</p>
                  <p className="mt-1.5 text-2xl font-bold tracking-tight text-white">
                    {stat.value}
                  </p>
                </div>
                <div
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border ${
                    isOrangeAccent
                      ? 'border-orange-400/35 bg-orange-500/10 text-orange-400'
                      : 'border-cyan-400/35 bg-cyan-500/10 text-cyan-400'
                  }`}
                >
                  <Icon className="h-5 w-5" />
                </div>
              </div>

              <div className="mt-3 flex items-center justify-between gap-2 border-t border-slate-800/80 pt-2.5">
                <span className="text-xs text-slate-400">{stat.detail}</span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-orange-300">
                  {stat.classification}
                </span>
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}
