import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  CheckSquare,
  Compass,
  Gauge,
  PhoneCall,
  ShieldCheck,
  Square,
  Timer,
} from 'lucide-react'

const TIER_STYLES = {
  'P1 - IMMEDIATE LIFE SAFETY': {
    badge: 'border-red-500/45 bg-red-500/15 text-red-300',
    bar: 'bg-gradient-to-r from-orange-500 to-red-500',
  },
  'P2 - URGENT INFRASTRUCTURE': {
    badge: 'border-orange-500/45 bg-orange-500/15 text-orange-300',
    bar: 'bg-gradient-to-r from-cyan-400 to-orange-400',
  },
  'P3 - MONITOR': {
    badge: 'border-cyan-500/45 bg-cyan-500/15 text-cyan-300',
    bar: 'bg-gradient-to-r from-emerald-400 to-cyan-400',
  },
}

const AGENT_NUMBERS = {
  agent_1: '01',
  agent_2: '02',
  agent_3: '03',
  agent_4: '04',
  agent_5: '05',
}

export default function AgentPipelinePanel({ pipelineResult }) {
  const [checkedItems, setCheckedItems] = useState({})

  useEffect(() => {
    setCheckedItems({})
  }, [pipelineResult?.run_id])

  if (!pipelineResult) {
    return (
      <section className="rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-4">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-orange-400" />
            <h2 className="text-base font-semibold text-white">
              Five-Agent Disaster Intelligence Orchestration
            </h2>
          </div>
          <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-[11px] font-medium text-cyan-300">
            5-Agent Ready
          </span>
        </div>

        <div className="mt-4 rounded-xl border border-dashed border-slate-700 bg-[#070f20] p-6 text-center">
          <p className="text-sm font-medium text-slate-200">
            No 5-agent orchestration run executed yet
          </p>
          <p className="mt-1.5 text-xs text-slate-400">
            Select an image or short UAV video, choose a Chennai corridor zone, and click{' '}
            <strong className="text-orange-300">Run Full 5-Agent Pipeline</strong> to view the sequential agent trace, 0–100 priority score, and dispatch checklist.
          </p>
        </div>
      </section>
    )
  }

  const tierStyle = TIER_STYLES[pipelineResult.triage_tier] || TIER_STYLES['P3 - MONITOR']
  const toggleCheck = (idx) => {
    setCheckedItems((prev) => ({ ...prev, [idx]: !prev[idx] }))
  }

  return (
    <section className="space-y-5 rounded-xl border border-cyan-500/25 bg-[#0b152c] p-5 shadow-lg">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Activity className="h-4 w-4 text-cyan-400" />
            <h2 className="text-base font-semibold text-white">
              Five-Agent Orchestration Trace
            </h2>
            <span className="rounded border border-cyan-400/35 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-cyan-300">
              {pipelineResult.run_id}
            </span>
            <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
              {pipelineResult.incident_id}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Source: <strong className="text-slate-200">{pipelineResult.source_file}</strong> &bull; Zone:{' '}
            <strong className="text-cyan-300">{pipelineResult.zone_selected}</strong> &bull; Total Runtime:{' '}
            <strong className="text-orange-300">{pipelineResult.total_execution_time_ms} ms</strong>
          </p>
        </div>

        <span className={`rounded-full border px-3 py-1 text-[11px] font-bold ${tierStyle.badge}`}>
          {pipelineResult.triage_tier}
        </span>
      </div>

      {/* Priority Score Bar (0-100) + Factor Breakdown */}
      <div className="rounded-xl border border-slate-800 bg-[#070f20] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
            <Gauge className="h-4 w-4 text-orange-400" />
            Transparent Triage &amp; Priority Score
          </span>
          <div className="flex items-center gap-2">
            <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] font-semibold text-slate-200">
              Severity: {pipelineResult.severity}
            </span>
            <span className="font-mono text-lg font-bold text-cyan-300">
              {pipelineResult.priority_score} / 100
            </span>
          </div>
        </div>

        <div className="mt-3 h-3 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className={`h-full rounded-full transition-all duration-500 ${tierStyle.bar}`}
            style={{ width: `${Math.max(4, pipelineResult.priority_score)}%` }}
          />
        </div>

        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {(pipelineResult.scoring_breakdown || []).map((factor) => (
            <div
              key={factor.factor}
              className="rounded-lg border border-slate-800/90 bg-[#0b152c] px-3 py-2 text-[11px]"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-200">{factor.factor}</span>
                <span className="font-mono font-bold text-cyan-300">
                  +{factor.points}/{factor.max_points}
                </span>
              </div>
              <p className="mt-0.5 text-slate-400">{factor.rationale}</p>
            </div>
          ))}
        </div>
      </div>

      {/* 5-Step Agent Trace Cards */}
      <div className="space-y-2.5">
        <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
          Sequential Agent Execution Log
        </p>

        {(pipelineResult.agents || []).map((agent) => {
          const hasWarn = agent.status === 'COMPLETED_WITH_WARNINGS'
          return (
            <div
              key={agent.agent_id}
              className="rounded-xl border border-slate-800 bg-[#081022] p-3.5 transition-colors hover:border-cyan-500/35"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-cyan-500/35 bg-cyan-500/10 font-mono text-xs font-bold text-cyan-300">
                    {AGENT_NUMBERS[agent.agent_id] || 'AG'}
                  </span>
                  <div>
                    <h3 className="text-xs font-semibold text-white">{agent.agent_name}</h3>
                    <p className="text-[11px] text-slate-400">{agent.provenance}</p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                  <span className="inline-flex items-center gap-1 rounded border border-slate-700 bg-[#0b152c] px-2 py-0.5 font-mono text-cyan-300">
                    <Timer className="h-3 w-3" />
                    {agent.execution_time_ms} ms
                  </span>
                  <span className="rounded border border-slate-700 bg-[#0b152c] px-2 py-0.5 text-slate-300">
                    Conf: {agent.confidence}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-semibold ${
                      hasWarn
                        ? 'border-orange-400/40 bg-orange-500/15 text-orange-300'
                        : 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
                    }`}
                  >
                    {hasWarn ? (
                      <AlertTriangle className="h-3 w-3" />
                    ) : (
                      <CheckCircle2 className="h-3 w-3" />
                    )}
                    {agent.status}
                  </span>
                </div>
              </div>

              <p className="mt-2 text-xs leading-relaxed text-slate-200">{agent.summary}</p>

              {/* Agent-specific extra detail pills */}
              {agent.agent_id === 'agent_2' && agent.findings?.uncertainty_flag && (
                <p className="mt-1.5 rounded border border-orange-500/30 bg-orange-500/10 px-2.5 py-1.5 text-[11px] text-orange-200">
                  <strong>Uncertainty Flag:</strong> {agent.findings.uncertainty_reason}
                </p>
              )}

              {agent.agent_id === 'agent_3' && (
                <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-300">
                  <span className="inline-flex items-center gap-1 rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
                    <Compass className="h-3 w-3" />
                    {agent.findings?.coordinate_source}
                  </span>
                  <span>{agent.findings?.drainage_context}</span>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* Actionable Response Checklist & Official Chennai Helplines */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-800 bg-[#070f20] p-4 lg:col-span-7">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-cyan-400" />
              Tactical Dispatch Checklist
            </span>
            <span className="rounded bg-orange-500/10 px-2 py-0.5 text-[10px] font-semibold text-orange-300 border border-orange-400/25">
              AI Advisory Plan
            </span>
          </div>

          <div className="mt-3 space-y-2">
            {(pipelineResult.dispatch_recommendations || []).map((rec, idx) => {
              const checked = Boolean(checkedItems[idx])
              return (
                <button
                  key={idx}
                  type="button"
                  onClick={() => toggleCheck(idx)}
                  className={`flex w-full items-start gap-2.5 rounded-lg border px-3 py-2 text-left text-xs transition-colors ${
                    checked
                      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200 line-through'
                      : 'border-slate-800 bg-[#0b152c] text-slate-200 hover:border-cyan-500/35'
                  }`}
                >
                  {checked ? (
                    <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  ) : (
                    <Square className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
                  )}
                  <span>{rec}</span>
                </button>
              )
            })}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#070f20] p-4 lg:col-span-5">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
            <PhoneCall className="h-4 w-4 text-orange-400" />
            Chennai / TN Escalation Contacts
          </span>
          <div className="mt-3 space-y-2">
            {(pipelineResult.emergency_contacts || []).map((contact) => (
              <div
                key={contact.number}
                className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#0b152c] px-3 py-2 text-xs"
              >
                <div>
                  <p className="font-medium text-slate-200">{contact.label}</p>
                  <p className="text-[10px] text-slate-400">{contact.agency}</p>
                </div>
                <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 font-mono text-xs font-bold text-cyan-300">
                  {contact.number}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
