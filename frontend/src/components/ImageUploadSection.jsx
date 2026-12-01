import { useRef, useState } from 'react'
import {
  AlertCircle,
  Box,
  Compass,
  Cpu,
  Download,
  FileImage,
  Film,
  Info,
  Loader2,
  MapPin,
  Play,
  ShieldAlert,
  Sparkles,
  Timer,
  UploadCloud,
} from 'lucide-react'

const SEVERITY_BADGE = {
  Critical: 'border-red-500/40 bg-red-500/15 text-red-300',
  High: 'border-orange-500/40 bg-orange-500/15 text-orange-300',
  Moderate: 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300',
  Low: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
  'None / Unclear': 'border-slate-500/40 bg-slate-500/15 text-slate-300',
}

const DEFAULT_ZONES = [
  'Adyar River Basin',
  'Velachery / Perungudi Low-Lying Corridor',
  'Ennore / Thiruvottiyur Creek',
  'Ambattur / Avadi Upper Catchment',
  'Marina / Cooum Coastal Strip',
]

const VIDEO_EXTS = ['.mp4', '.avi', '.mov']

function isVideoFile(file) {
  if (!file) return false
  const name = file.name.toLowerCase()
  return file.type.startsWith('video/') || VIDEO_EXTS.some((ext) => name.endsWith(ext))
}

export default function ImageUploadSection({
  zones = [],
  selectedZone = DEFAULT_ZONES[0],
  onSelectZone,
  onAnalysisComplete,
  onPipelineComplete,
}) {
  const fileInputRef = useRef(null)
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [selectedIsVideo, setSelectedIsVideo] = useState(false)
  const [includeGemini, setIncludeGemini] = useState(true)

  const [processing, setProcessing] = useState(false)
  const [statusLabel, setStatusLabel] = useState('')
  const [detectionResult, setDetectionResult] = useState(null)
  const [activeFrameIdx, setActiveFrameIdx] = useState(0)
  const [geminiResult, setGeminiResult] = useState(null)
  const [geminiError, setGeminiError] = useState(null)
  const [errorMsg, setErrorMsg] = useState(null)

  const zoneOptions = zones.length > 0 ? zones.map((z) => z.zone_name) : DEFAULT_ZONES

  const handleFilePick = (file) => {
    if (!file) return
    setErrorMsg(null)
    setGeminiError(null)
    setDetectionResult(null)
    setGeminiResult(null)
    setActiveFrameIdx(0)
    setSelectedFile(file)

    const video = isVideoFile(file)
    setSelectedIsVideo(video)

    if (previewUrl) {
      URL.revokeObjectURL(previewUrl)
    }
    if ((file.type.startsWith('image/') && file.type !== 'image/tiff') || video) {
      setPreviewUrl(URL.createObjectURL(file))
    } else {
      setPreviewUrl(null)
    }
  }

  const handleProcessMedia = async () => {
    if (!selectedFile) return
    setProcessing(true)
    setErrorMsg(null)
    setGeminiError(null)
    setDetectionResult(null)
    setGeminiResult(null)

    try {
      setStatusLabel(
        selectedIsVideo
          ? 'Sampling video frames & running YOLO detection...'
          : 'Running pretrained YOLO object detection...'
      )

      const detectForm = new FormData()
      detectForm.append('file', selectedFile)
      const detectRes = await fetch('/api/imagery/detect', {
        method: 'POST',
        body: detectForm,
      })
      const detectJson = await detectRes.json()
      if (!detectRes.ok) {
        throw new Error(detectJson.detail || 'YOLO detection failed')
      }

      setDetectionResult(detectJson)
      setActiveFrameIdx(0)

      let geminiJson = null
      if (!selectedIsVideo && includeGemini) {
        setStatusLabel('Running Gemini visual disaster assessment...')
        try {
          const analyzeForm = new FormData()
          analyzeForm.append('file', selectedFile)
          const analyzeRes = await fetch('/api/imagery/analyze', {
            method: 'POST',
            body: analyzeForm,
          })
          const parsedGemini = await analyzeRes.json()
          if (!analyzeRes.ok) {
            throw new Error(parsedGemini.detail || 'Gemini analysis failed')
          }
          geminiJson = parsedGemini
          setGeminiResult(parsedGemini)
        } catch (gErr) {
          setGeminiError(
            gErr.message || 'Gemini visual interpretation unavailable right now.'
          )
        }
      }

      if (onAnalysisComplete) {
        onAnalysisComplete({
          detection: detectJson,
          analysis: geminiJson,
        })
      }
    } catch (err) {
      setErrorMsg(err.message || 'Could not process media with the FastAPI backend.')
    } finally {
      setProcessing(false)
      setStatusLabel('')
    }
  }

  const handleRunFiveAgentPipeline = async () => {
    if (!selectedFile) return
    setProcessing(true)
    setErrorMsg(null)
    setGeminiError(null)
    setStatusLabel('Orchestrating 5-Agent Disaster Intelligence Pipeline...')

    try {
      const formData = new FormData()
      formData.append('zone', selectedZone)

      if (detectionResult?.upload_id) {
        formData.append('existing_upload_id', detectionResult.upload_id)
        formData.append('existing_detection_json', JSON.stringify(detectionResult))
        if (geminiResult) {
          formData.append('existing_analysis_json', JSON.stringify(geminiResult))
        }
      } else {
        formData.append('file', selectedFile)
      }

      const res = await fetch('/api/pipeline/run', {
        method: 'POST',
        body: formData,
      })
      const pipelineJson = await res.json()
      if (!res.ok) {
        throw new Error(pipelineJson.detail || '5-Agent pipeline failed')
      }

      if (pipelineJson.detection_payload) {
        setDetectionResult(pipelineJson.detection_payload)
        setActiveFrameIdx(0)
      }
      if (pipelineJson.gemini_payload) {
        setGeminiResult(pipelineJson.gemini_payload)
      }

      if (onPipelineComplete) {
        onPipelineComplete(pipelineJson)
      }
    } catch (err) {
      setErrorMsg(err.message || '5-Agent orchestration failed.')
    } finally {
      setProcessing(false)
      setStatusLabel('')
    }
  }

  const annotatedFrames = detectionResult?.annotated_frames || []
  const currentFrame = annotatedFrames[activeFrameIdx] || annotatedFrames[0]
  const detections = detectionResult?.detections || []
  const assessment = geminiResult?.assessment
  const metadata = geminiResult?.metadata || detectionResult?.metadata

  return (
    <section className="flex flex-col rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <UploadCloud className="h-4 w-4 text-cyan-400" />
            <h2 className="text-base font-semibold text-white">
              Disaster Imagery &amp; UAV Video Analysis
            </h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Upload images (JPEG, PNG, WebP, TIFF &le;15 MB) or short UAV/drone videos (MP4, AVI, MOV &le;50 MB).
          </p>
        </div>

        <span className="inline-flex items-center gap-1 rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[11px] font-medium text-cyan-300">
          <Box className="h-3 w-3" />
          YOLO + Gemini + 5 Agents
        </span>
      </div>

      {/* Chennai Zone Selector */}
      <div className="mt-4 rounded-lg border border-slate-800 bg-[#081022] p-3">
        <label
          htmlFor="chennai-zone-select"
          className="flex items-center gap-1.5 text-[11px] font-semibold text-cyan-300 uppercase"
        >
          <MapPin className="h-3.5 w-3.5 text-orange-400" />
          Chennai Corridor / Zone Context (Fallback if No EXIF GPS)
        </label>
        <select
          id="chennai-zone-select"
          value={selectedZone}
          onChange={(e) => onSelectZone && onSelectZone(e.target.value)}
          className="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0b152c] px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
        >
          {zoneOptions.map((zoneName) => (
            <option key={zoneName} value={zoneName}>
              {zoneName}
            </option>
          ))}
        </select>
      </div>

      {/* Drop / Click Zone */}
      <div
        onClick={() => fileInputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault()
          handleFilePick(e.dataTransfer.files?.[0])
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            fileInputRef.current?.click()
          }
        }}
        className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-cyan-500/30 bg-[#070f20] px-4 py-6 text-center transition-colors hover:border-cyan-400/60 hover:bg-[#09152b]"
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,image/tiff,video/mp4,video/avi,video/x-msvideo,video/quicktime,.mp4,.avi,.mov"
          className="hidden"
          onChange={(e) => handleFilePick(e.target.files?.[0])}
        />

        <div className="flex h-11 w-11 items-center justify-center rounded-full border border-cyan-400/30 bg-cyan-500/10 text-cyan-400">
          {selectedIsVideo ? (
            <Film className="h-5 w-5" />
          ) : (
            <FileImage className="h-5 w-5" />
          )}
        </div>
        <p className="mt-3 text-sm font-medium text-slate-200">
          Click to choose an image or short video, or drag &amp; drop here
        </p>
        <p className="mt-1 text-xs text-slate-400">
          Videos sample 1 frame/sec (max 12 frames) &bull; Images extract EXIF GPS if available
        </p>
      </div>

      {/* Selected File Preview & Controls */}
      {selectedFile && (
        <div className="mt-4 space-y-3 rounded-lg border border-slate-700/80 bg-[#081022] p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              {previewUrl && !selectedIsVideo ? (
                <img
                  src={previewUrl}
                  alt="Selected disaster preview"
                  className="h-12 w-12 rounded-md border border-slate-700 object-cover"
                />
              ) : (
                <div className="flex h-12 w-12 items-center justify-center rounded-md border border-slate-700 bg-slate-900 text-cyan-400">
                  {selectedIsVideo ? (
                    <Film className="h-5 w-5" />
                  ) : (
                    <FileImage className="h-5 w-5" />
                  )}
                </div>
              )}
              <div>
                <p className="text-xs font-semibold text-white">{selectedFile.name}</p>
                <p className="text-[11px] text-slate-400">
                  {(selectedFile.size / 1024).toFixed(1)} KB &bull;{' '}
                  {selectedIsVideo ? 'Video (1 fps frame sampling)' : 'Image'}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleProcessMedia}
                disabled={processing}
                className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/40 bg-[#0b152c] px-3 py-2 text-xs font-semibold text-cyan-300 transition-colors hover:bg-cyan-500/15 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Box className="h-3.5 w-3.5" />
                {selectedIsVideo ? 'YOLO Frames Only' : 'YOLO + Gemini Only'}
              </button>

              <button
                type="button"
                onClick={handleRunFiveAgentPipeline}
                disabled={processing}
                className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-cyan-500 to-orange-400 px-3.5 py-2 text-xs font-bold text-slate-950 transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {processing ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    {statusLabel || 'Running...'}
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" />
                    Run Full 5-Agent Pipeline
                  </>
                )}
              </button>
            </div>
          </div>

          {!selectedIsVideo && (
            <label className="flex cursor-pointer items-center gap-2 border-t border-slate-800 pt-2.5 text-[11px] text-slate-300">
              <input
                type="checkbox"
                checked={includeGemini}
                onChange={(e) => setIncludeGemini(e.target.checked)}
                className="h-3.5 w-3.5 accent-cyan-400"
              />
              <span>
                Include Gemini Visual Assessment when running standalone &ldquo;YOLO + Gemini Only&rdquo;
              </span>
            </label>
          )}
        </div>
      )}

      {/* Pipeline Error */}
      {errorMsg && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-orange-500/40 bg-orange-500/10 p-3.5 text-xs text-orange-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-orange-400" />
          <div>
            <p className="font-semibold text-orange-300">Processing Error</p>
            <p className="mt-0.5">{errorMsg}</p>
          </div>
        </div>
      )}

      {/* SECTION A: Pretrained YOLO Object Detection Results */}
      {detectionResult && (
        <div className="mt-4 space-y-3 rounded-xl border border-cyan-500/35 bg-[#070f20] p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div className="flex items-center gap-2 font-semibold text-cyan-300">
              <Box className="h-4 w-4 shrink-0" />
              <span>Pretrained YOLO Object Detection</span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="rounded border border-cyan-400/35 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-cyan-300">
                {detectionResult.detection_classification}
              </span>
              <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-200">
                {detectionResult.weights_file}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-800 bg-[#0b152c] p-2.5">
              <p className="text-[10px] text-slate-400 uppercase">Detections</p>
              <p className="mt-0.5 text-base font-bold text-white">
                {detectionResult.total_detections}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#0b152c] p-2.5">
              <p className="flex items-center gap-1 text-[10px] text-slate-400 uppercase">
                <Timer className="h-3 w-3 text-cyan-400" />
                Inference
              </p>
              <p className="mt-0.5 text-base font-bold text-cyan-300">
                {detectionResult.inference_time_ms} ms
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#0b152c] p-2.5">
              <p className="flex items-center gap-1 text-[10px] text-slate-400 uppercase">
                <Cpu className="h-3 w-3 text-orange-400" />
                Device
              </p>
              <p className="mt-0.5 font-mono text-sm font-bold text-orange-300 uppercase">
                {detectionResult.device}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#0b152c] p-2.5">
              <p className="text-[10px] text-slate-400 uppercase">Frames</p>
              <p className="mt-0.5 text-base font-bold text-white">
                {detectionResult.frames_processed}
              </p>
            </div>
          </div>

          {currentFrame?.image_url && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-semibold text-slate-300 uppercase">
                  Annotated Output ({detectionResult.source_type === 'video' ? `Frame ${currentFrame.frame_index} • ${currentFrame.timestamp}` : 'Image'})
                </span>
                {detectionResult.annotated_video_url && (
                  <a
                    href={detectionResult.annotated_video_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[11px] font-medium text-cyan-300 hover:bg-cyan-500/20"
                  >
                    <Download className="h-3 w-3" />
                    Annotated MP4
                  </a>
                )}
              </div>

              <div className="overflow-hidden rounded-lg border border-slate-700 bg-black/50">
                <img
                  src={currentFrame.image_url}
                  alt="YOLO annotated detection output"
                  className="max-h-72 w-full object-contain"
                />
              </div>

              {annotatedFrames.length > 1 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {annotatedFrames.map((frm, idx) => (
                    <button
                      key={frm.frame_index}
                      type="button"
                      onClick={() => setActiveFrameIdx(idx)}
                      className={`rounded border px-2 py-1 font-mono text-[10px] transition-colors ${
                        idx === activeFrameIdx
                          ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200'
                          : 'border-slate-700 bg-[#0b152c] text-slate-400 hover:text-white'
                      }`}
                    >
                      F{frm.frame_index} ({frm.timestamp}) &bull; {frm.detection_count}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          <div>
            <p className="mb-2 text-[11px] font-semibold text-slate-300 uppercase">
              Detected Objects Table ({detections.length})
            </p>
            {detections.length > 0 ? (
              <div className="max-h-56 overflow-auto rounded-lg border border-slate-800">
                <table className="w-full border-collapse text-left text-[11px]">
                  <thead className="sticky top-0 bg-[#0b152c] text-slate-400">
                    <tr>
                      <th className="border-b border-slate-800 px-3 py-2">Class</th>
                      <th className="border-b border-slate-800 px-3 py-2">Conf.</th>
                      <th className="border-b border-slate-800 px-3 py-2">BBox [x1, y1, x2, y2]</th>
                      <th className="border-b border-slate-800 px-3 py-2">Frame / Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 bg-[#081022]">
                    {detections.map((det) => (
                      <tr key={det.record_id} className="hover:bg-[#0e1b36]">
                        <td className="px-3 py-2 font-medium text-white">
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                              det.is_disaster_relevant
                                ? 'border border-orange-400/35 bg-orange-500/15 text-orange-300'
                                : 'border border-slate-700 bg-slate-800 text-slate-200'
                            }`}
                          >
                            {det.object_class}
                          </span>
                        </td>
                        <td className="px-3 py-2 font-mono text-cyan-300">
                          {(det.confidence * 100).toFixed(1)}%
                        </td>
                        <td className="px-3 py-2 font-mono text-slate-300">
                          [{det.bbox.join(', ')}]
                        </td>
                        <td className="px-3 py-2 text-slate-400">
                          F{det.frame_index} &bull; {det.timestamp}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="rounded-lg border border-slate-800 bg-[#0b152c] p-3 text-[11px] text-slate-400">
                0 COCO objects detected above confidence threshold (25%). No detections were fabricated.
              </p>
            )}
          </div>
        </div>
      )}

      {geminiError && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-orange-500/40 bg-orange-500/10 p-3 text-xs text-orange-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-orange-400" />
          <span>
            <strong>Gemini Visual Assessment Skipped/Failed:</strong> {geminiError}
          </span>
        </div>
      )}

      {/* SECTION B: Gemini AI_IMAGE_INTERPRETATION (Strictly Separated) */}
      {geminiResult && assessment && (
        <div className="mt-4 space-y-3 rounded-xl border border-orange-500/30 bg-[#070f20] p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div className="flex items-center gap-2 font-semibold text-emerald-300">
              <Sparkles className="h-4 w-4 shrink-0 text-orange-400" />
              <span>Gemini Assessment: {assessment.primary_hazard_category}</span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="rounded border border-orange-400/35 bg-orange-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-orange-300">
                {geminiResult.assessment_classification}
              </span>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                  SEVERITY_BADGE[assessment.severity_level] || SEVERITY_BADGE['None / Unclear']
                }`}
              >
                Severity: {assessment.severity_level}
              </span>
            </div>
          </div>

          <div className="flex items-start gap-2 rounded-lg border border-orange-400/25 bg-orange-500/10 px-3 py-2 text-[11px] text-orange-200">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-orange-400" />
            <span>{geminiResult.validation_disclaimer}</span>
          </div>

          <div>
            <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
              Hazard Summary
            </p>
            <p className="mt-1 leading-relaxed text-slate-200">{assessment.hazard_summary}</p>
          </div>

          {metadata && (
            <div className="rounded-lg border border-slate-800 bg-[#0b152c] p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-cyan-300 uppercase">
                  <Compass className="h-3.5 w-3.5" />
                  Image Metadata &amp; GNSS Status
                </span>
                <span
                  className={`rounded px-2 py-0.5 font-mono text-[10px] font-semibold ${
                    metadata.location_status === 'GNSS_EXTRACTED_FROM_EXIF'
                      ? 'border border-emerald-500/30 bg-emerald-500/15 text-emerald-300'
                      : 'border border-orange-400/30 bg-orange-500/15 text-orange-300'
                  }`}
                >
                  {metadata.location_status}
                </span>
              </div>
              <div className="mt-2 grid grid-cols-2 gap-2 text-[11px] text-slate-300">
                <span>
                  <strong className="text-slate-400">Format:</strong> {metadata.format || 'Unknown'}
                </span>
                <span>
                  <strong className="text-slate-400">Resolution:</strong>{' '}
                  {metadata.resolution?.label || 'Unknown'}
                </span>
              </div>
            </div>
          )}

          <div className="rounded-lg border border-slate-800 bg-[#081022] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-300 uppercase">
                <Info className="h-3.5 w-3.5 text-cyan-400" />
                Explainable Reasoning &amp; Uncertainty
              </span>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-cyan-300">
                Confidence: {assessment.confidence_level} &bull; {geminiResult.model_used}
              </span>
            </div>
            <p className="mt-1.5 text-[11px] leading-relaxed text-slate-300">
              {assessment.explainable_reasoning}
            </p>
            <p className="mt-1.5 text-[11px] text-orange-200/90">
              <strong>Uncertainty Notes:</strong> {assessment.uncertainty_notes}
            </p>
          </div>
        </div>
      )}
    </section>
  )
}
