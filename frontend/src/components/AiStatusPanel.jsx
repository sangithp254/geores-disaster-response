import { Bot, Box, Building2, CheckCircle2, Clock3, Radio, Sparkles } from 'lucide-react'

export default function AiStatusPanel({
  aiStatus,
  agencies,
  latestAnalysis,
  latestDetection,
  showAgencies = true,
}) {
  const isReady = Boolean(aiStatus?.pipeline_ready)
  const yoloStatus = aiStatus?.yolo_status

  const activeSummary = latestAnalysis
    ? {
        filename: latestAnalysis.metadata?.filename,
        primary_hazard_category: latestAnalysis.assessment?.primary_hazard_category,
        severity_level: latestAnalysis.assessment?.severity_level,
        confidence_level: latestAnalysis.assessment?.confidence_level,
        location_status: latestAnalysis.metadata?.location_status,
        assessment_classification: latestAnalysis.assessment_classification,
      }
    : aiStatus?.latest_analysis

  const activeDetection = latestDetection
    ? {
        filename: latestDetection.source_file,
        source_type: latestDetection.source_type,
        weights_file: latestDetection.weights_file,
        device: latestDetection.device,
        inference_time_ms: latestDetection.inference_time_ms,
        total_detections: latestDetection.total_detections,
      }
    : aiStatus?.latest_detection

  const pipelineSteps = [
    {
      step: '1. Media Ingestion & EXIF/GNSS Check',
      detail: 'Images (15 MB) & UAV Videos (50 MB @ 1 fps) + WGS84 EXIF extraction',
      ready: true,
    },
    {
      step: '2. Pretrained YOLO Object Detection',
      detail: `${yoloStatus?.weights_file || 'yolo26n.pt'} on ${(yoloStatus?.device || 'cpu').toUpperCase()} (YOLO_OBJECT_DETECTION)`,
      ready: true,
    },
    {
      step: '3. Gemini Visual Interpretation',
      detail: isReady
        ? `Connected via ${aiStatus?.model || 'gemini-4-hydrogen'} (AI_IMAGE_INTERPRETATION)`
        : 'Waiting for GEMINI_API_KEY in backend/.env',
      ready: isReady,
    },
    {
      step: '4. Official Agency Coordination',
      detail: 'NDMA / TNSDMA / IMD live workflow integration (Planned)',
      ready: false,
    },
  ]

  return (
    <div className="space-y-6">
      {/* AI Analysis Status Card */}
      <section className="rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-800 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <Bot className="h-4 w-4 text-orange-400" />
              <h2 className="text-base font-semibold text-white">
                AI &amp; Vision Pipeline Status
              </h2>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Separates pretrained YOLO detections from Gemini AI image interpretation.
            </p>
          </div>

          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
              isReady
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                : 'border-orange-400/40 bg-orange-500/10 text-orange-300'
            }`}
          >
            {isReady ? <Sparkles className="h-3 w-3" /> : <Clock3 className="h-3 w-3" />}
            {aiStatus?.engine_state || 'Standby'}
          </span>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-slate-700/70 bg-[#081022] p-3">
            <p className="text-[11px] text-slate-400 uppercase">Stored Media</p>
            <p className="mt-1 text-xl font-bold text-cyan-300">
              {aiStatus?.imagery_queue_count ?? 0}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/70 bg-[#081022] p-3">
            <p className="text-[11px] text-slate-400 uppercase">YOLO Records</p>
            <p className="mt-1 text-xl font-bold text-orange-300">
              {aiStatus?.total_detection_records ?? 0}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/70 bg-[#081022] p-3">
            <p className="text-[11px] text-slate-400 uppercase">Compute</p>
            <p className="mt-1 font-mono text-sm font-semibold text-cyan-300 uppercase">
              {yoloStatus?.device || 'cpu'}
            </p>
          </div>
        </div>

        {/* Latest YOLO Detection Summary */}
        {activeDetection && (
          <div className="mt-4 rounded-lg border border-cyan-500/30 bg-[#071226] p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-cyan-300">
                <Box className="h-3.5 w-3.5" />
                Latest YOLO Run: {activeDetection.filename}
              </span>
              <span className="rounded bg-cyan-500/15 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
                {activeDetection.weights_file}
              </span>
            </div>
            <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-300">
              <span>
                <strong>Detections:</strong> {activeDetection.total_detections}
              </span>
              <span>
                <strong>Latency:</strong> {activeDetection.inference_time_ms} ms
              </span>
              <span>
                <strong>Type:</strong> {activeDetection.source_type}
              </span>
            </div>
          </div>
        )}

        {/* Latest Gemini Analysis Summary */}
        {activeSummary && (
          <div className="mt-3 rounded-lg border border-orange-500/30 bg-[#071226] p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-orange-300">
                Latest Gemini Assessment: {activeSummary.filename}
              </span>
              <span className="rounded bg-orange-500/15 px-2 py-0.5 font-mono text-[10px] text-orange-300">
                {activeSummary.assessment_classification}
              </span>
            </div>
            <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-300">
              <span>
                <strong>Hazard:</strong> {activeSummary.primary_hazard_category}
              </span>
              <span>
                <strong>Severity:</strong> {activeSummary.severity_level}
              </span>
              <span>
                <strong>GNSS:</strong> {activeSummary.location_status}
              </span>
            </div>
          </div>
        )}

        {/* Pipeline Stages */}
        <div className="mt-4 space-y-2">
          {pipelineSteps.map((item) => (
            <div
              key={item.step}
              className="flex items-center justify-between gap-3 rounded-lg border border-slate-800/90 bg-[#081022] px-3 py-2"
            >
              <div>
                <p className="text-xs font-medium text-white">{item.step}</p>
                <p className="text-[11px] text-slate-400">{item.detail}</p>
              </div>
              {item.ready ? (
                <span className="inline-flex shrink-0 items-center gap-1 rounded border border-emerald-500/30 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                  <CheckCircle2 className="h-3 w-3" />
                  Active
                </span>
              ) : (
                <span className="shrink-0 rounded bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-400">
                  Pending
                </span>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Indian Agency & Dataset Readiness */}
      {showAgencies && (
        <section className="rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
          <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-800 pb-4">
            <div>
              <div className="flex items-center gap-2">
                <Building2 className="h-4 w-4 text-cyan-400" />
                <h2 className="text-base font-semibold text-white">
                  Indian Agency &amp; Dataset Integrations
                </h2>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                Planned public datasets &amp; authorities. None are connected live in this stage.
              </p>
            </div>
            <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-slate-300">
              Live Feeds: Offline
            </span>
          </div>

          <div className="mt-4 space-y-2.5">
            {agencies.map((agency) => (
              <div
                key={agency.agency}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#081022] px-3.5 py-2.5"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-cyan-300">
                      {agency.agency}
                    </span>
                    <span className="text-xs text-slate-300">
                      {agency.full_name}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-400">{agency.role}</p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[10px] font-medium text-slate-400">
                  <Radio className="h-2.5 w-2.5 text-orange-400" />
                  {agency.connection_status}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
