import { useCallback, useEffect, useState } from 'react'
import { Download, FileJson, Info, Menu, RefreshCw } from 'lucide-react'
import AgentPipelinePanel from './components/AgentPipelinePanel'
import AiStatusPanel from './components/AiStatusPanel'
import ChennaiMap from './components/ChennaiMap'
import ImageUploadSection from './components/ImageUploadSection'
import IncidentList from './components/IncidentList'
import Sidebar from './components/Sidebar'
import StatCards from './components/StatCards'

export default function App() {
  const [activeTab, setActiveTab] = useState('overview')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [backendStatus, setBackendStatus] = useState('checking')
  const [overview, setOverview] = useState(null)
  const [regions, setRegions] = useState([])
  const [zones, setZones] = useState([])
  const [selectedZone, setSelectedZone] = useState('Adyar River Basin')
  const [selectedCity, setSelectedCity] = useState('Chennai')
  const [focusedIncidentId, setFocusedIncidentId] = useState(null)
  const [latestAnalysis, setLatestAnalysis] = useState(null)
  const [latestDetection, setLatestDetection] = useState(null)
  const [latestPipeline, setLatestPipeline] = useState(null)
  const [loadError, setLoadError] = useState(null)

  const fetchDashboardData = useCallback(async () => {
    setBackendStatus('checking')
    setLoadError(null)
    try {
      const [healthRes, overviewRes, regionsRes, zonesRes] = await Promise.all([
        fetch('/api/health'),
        fetch('/api/dashboard/overview'),
        fetch('/api/regions'),
        fetch('/api/zones'),
      ])

      if (!healthRes.ok || !overviewRes.ok || !regionsRes.ok || !zonesRes.ok) {
        throw new Error('Backend returned an unexpected response.')
      }

      const overviewJson = await overviewRes.json()
      const regionsJson = await regionsRes.json()
      const zonesJson = await zonesRes.json()

      setOverview(overviewJson)
      setRegions(regionsJson.regions || [])
      setZones(zonesJson.zones || [])
      setBackendStatus('online')
    } catch (err) {
      setBackendStatus('offline')
      setLoadError(
        err.message ||
          'Unable to connect to the FastAPI backend. Make sure uvicorn is running on port 8000.'
      )
    }
  }, [])

  useEffect(() => {
    fetchDashboardData()
  }, [fetchDashboardData])

  const handlePipelineComplete = (pipelineResult) => {
    setLatestPipeline(pipelineResult)
    if (pipelineResult?.incident_id) {
      setFocusedIncidentId(pipelineResult.incident_id)
    }
    if (pipelineResult?.detection_payload) {
      setLatestDetection(pipelineResult.detection_payload)
    }
    if (pipelineResult?.gemini_payload) {
      setLatestAnalysis(pipelineResult.gemini_payload)
    }
    fetchDashboardData()
  }

  const handleSelectCity = (cityName) => {
    setFocusedIncidentId(null)
    setSelectedCity(cityName)
  }

  const stats = overview?.statistics?.items || []
  const incidents = overview?.incidents || []
  const agencies = overview?.agency_integrations || []
  const aiStatus = overview?.ai_analysis_status
  const regionalContext = overview?.regional_context || {
    country: 'India',
    state: 'Tamil Nadu',
    city: 'Chennai',
    center: { lat: 13.0827, lon: 80.2707 },
  }

  return (
    <div className="flex min-h-screen bg-[#050b16] text-slate-100">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        backendStatus={backendStatus}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Command Header */}
        <header className="sticky top-0 z-20 border-b border-cyan-500/20 bg-[#070f20]/90 px-4 py-3.5 backdrop-blur-md sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-slate-700 bg-[#0b152c] p-2 text-slate-300 hover:text-white lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-5 w-5" />
              </button>

              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-bold tracking-wide text-white sm:text-lg">
                    GeoRes Command Overview
                  </h2>
                  <span className="rounded border border-cyan-400/35 bg-cyan-500/10 px-2 py-0.5 text-[11px] font-semibold text-cyan-300">
                    Chennai, Tamil Nadu, India
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  Geospatial Intelligence &amp; Disaster Response &bull; Units: km / m / &deg;C
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <a
                href="/api/export/csv"
                download="geores_incidents.csv"
                className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/30 bg-[#0b152c] px-2.5 py-1.5 text-xs font-medium text-cyan-300 transition-colors hover:border-cyan-400 hover:bg-cyan-500/10"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </a>
              <a
                href="/api/export/geojson"
                download="geores_incidents.geojson"
                className="inline-flex items-center gap-1.5 rounded-lg border border-orange-400/35 bg-[#0b152c] px-2.5 py-1.5 text-xs font-medium text-orange-300 transition-colors hover:border-orange-400 hover:bg-orange-500/10"
              >
                <FileJson className="h-3.5 w-3.5" />
                Export GeoJSON
              </a>
              <button
                type="button"
                onClick={fetchDashboardData}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-[#0b152c] px-2.5 py-1.5 text-xs font-medium text-slate-200 transition-colors hover:border-cyan-400 hover:text-white"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </button>
            </div>
          </div>
        </header>

        {/* Main Workspace */}
        <main className="mx-auto w-full max-w-7xl flex-1 space-y-6 p-4 sm:p-6">
          {/* Transparent Data Banner */}
          <div className="flex flex-wrap items-start gap-3 rounded-xl border border-orange-400/30 bg-orange-500/10 px-4 py-3 text-xs text-orange-100">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-orange-400" />
            <div className="space-y-0.5">
              <p className="font-semibold text-orange-200">
                Data Transparency Notice (Live vs Pipeline vs Demonstration)
              </p>
              <p className="text-orange-100/85">
                <strong>Pipeline Data:</strong> Runs labelled <code>AI_PIPELINE_ASSESSMENT</code> come from your real 5-agent media uploads.{' '}
                <strong>Demonstration Data:</strong> Static Chennai scenarios labelled <code>DEMONSTRATION</code> are reference samples.{' '}
                <strong>Live Agency Feeds:</strong> IMD, TNSDMA, NDMA, INCOIS, and ISRO/NRSC are not connected yet.
              </p>
            </div>
          </div>

          {loadError && (
            <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-200">
              {loadError}
            </div>
          )}

          {activeTab === 'overview' && (
            <>
              <StatCards stats={stats} />

              <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
                <div className="space-y-6 xl:col-span-7">
                  <ChennaiMap
                    regionalContext={regionalContext}
                    regions={regions}
                    zones={zones}
                    incidents={incidents}
                    selectedCity={selectedCity}
                    onSelectCity={handleSelectCity}
                    focusedIncidentId={focusedIncidentId}
                  />
                  <AgentPipelinePanel pipelineResult={latestPipeline} />
                  <IncidentList
                    incidents={incidents}
                    selectedIncidentId={focusedIncidentId}
                    onSelectIncident={(id) => setFocusedIncidentId(id)}
                  />
                </div>

                <div className="space-y-6 xl:col-span-5">
                  <ImageUploadSection
                    zones={zones}
                    selectedZone={selectedZone}
                    onSelectZone={setSelectedZone}
                    onAnalysisComplete={(result) => {
                      if (result?.detection) setLatestDetection(result.detection)
                      if (result?.analysis) setLatestAnalysis(result.analysis)
                      fetchDashboardData()
                    }}
                    onPipelineComplete={handlePipelineComplete}
                  />
                  <AiStatusPanel
                    aiStatus={aiStatus}
                    agencies={agencies}
                    latestAnalysis={latestAnalysis}
                    latestDetection={latestDetection}
                  />
                </div>
              </div>
            </>
          )}

          {activeTab === 'pipeline' && (
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
              <div className="xl:col-span-5">
                <ImageUploadSection
                  zones={zones}
                  selectedZone={selectedZone}
                  onSelectZone={setSelectedZone}
                  onAnalysisComplete={(result) => {
                    if (result?.detection) setLatestDetection(result.detection)
                    if (result?.analysis) setLatestAnalysis(result.analysis)
                    fetchDashboardData()
                  }}
                  onPipelineComplete={handlePipelineComplete}
                />
              </div>
              <div className="xl:col-span-7">
                <AgentPipelinePanel pipelineResult={latestPipeline} />
              </div>
            </div>
          )}

          {activeTab === 'incidents' && (
            <>
              <StatCards stats={stats} />
              <IncidentList
                incidents={incidents}
                selectedIncidentId={focusedIncidentId}
                onSelectIncident={(id) => {
                  setFocusedIncidentId(id)
                  setActiveTab('map')
                }}
              />
            </>
          )}

          {activeTab === 'map' && (
            <ChennaiMap
              regionalContext={regionalContext}
              regions={regions}
              zones={zones}
              incidents={incidents}
              selectedCity={selectedCity}
              onSelectCity={handleSelectCity}
              focusedIncidentId={focusedIncidentId}
            />
          )}

          {activeTab === 'imagery' && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <ImageUploadSection
                zones={zones}
                selectedZone={selectedZone}
                onSelectZone={setSelectedZone}
                onAnalysisComplete={(result) => {
                  if (result?.detection) setLatestDetection(result.detection)
                  if (result?.analysis) setLatestAnalysis(result.analysis)
                  fetchDashboardData()
                }}
                onPipelineComplete={handlePipelineComplete}
              />
              <AiStatusPanel
                aiStatus={aiStatus}
                agencies={agencies}
                latestAnalysis={latestAnalysis}
                latestDetection={latestDetection}
                showAgencies={false}
              />
            </div>
          )}

          {activeTab === 'agencies' && (
            <AiStatusPanel
              aiStatus={aiStatus}
              agencies={agencies}
              latestAnalysis={latestAnalysis}
              latestDetection={latestDetection}
            />
          )}
        </main>
      </div>
    </div>
  )
}
