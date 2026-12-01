import { useEffect, useRef } from 'react'
import { Compass, Layers, MapPin } from 'lucide-react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'

const CHENNAI_CENTER = [13.0827, 80.2707]

const FALLBACK_CORRIDORS = [
  {
    zone_name: 'Adyar River Basin',
    centroid_lat: 13.0125,
    centroid_lon: 80.2355,
    drainage_context: 'Adyar River floodplain corridor (Saidapet–Guindy–Kotturpuram–Adyar estuary).',
    staging_zone_guidance: 'Higher-elevation municipal transit staging along Guindy–Adyar corridor',
  },
  {
    zone_name: 'Velachery / Perungudi Low-Lying Corridor',
    centroid_lat: 12.9765,
    centroid_lon: 80.2212,
    drainage_context: 'Pallikaranai marshland basin and South Buckingham Canal link.',
    staging_zone_guidance: 'Elevated arterial staging along Velachery–Taramani / OMR corridor',
  },
  {
    zone_name: 'Ennore / Thiruvottiyur Creek',
    centroid_lat: 13.2145,
    centroid_lon: 80.3208,
    drainage_context: 'Kosasthalaiyar River mouth, Ennore Creek tidal wetlands & coastal corridor.',
    staging_zone_guidance: 'Inland high-ground relief staging west of Tiruvottiyur High Road',
  },
  {
    zone_name: 'Ambattur / Avadi Upper Catchment',
    centroid_lat: 13.1143,
    centroid_lon: 80.1548,
    drainage_context: 'Ambattur–Korattur–Retteri lake surplus chain draining east toward Cooum.',
    staging_zone_guidance: 'Elevated institutional grounds along MTH Road / Ambattur rim',
  },
  {
    zone_name: 'Marina / Cooum Coastal Strip',
    centroid_lat: 13.0604,
    centroid_lon: 80.2824,
    drainage_context: 'Cooum River mouth and Marina coastal frontage.',
    staging_zone_guidance: 'Inland Triplicane–Chepauk elevated corridor away from beachfront surge',
  },
]

function getIncidentColor(incident) {
  const tier = String(incident.triage_tier || '')
  const sev = String(incident.severity || '').toUpperCase()
  if (tier.startsWith('P1') || sev === 'CRITICAL') {
    return { stroke: '#ef4444', fill: '#ef4444', label: 'P1 / Critical' }
  }
  if (tier.startsWith('P2') || sev === 'HIGH') {
    return { stroke: '#f59e0b', fill: '#f59e0b', label: 'P2 / High' }
  }
  return { stroke: '#10b981', fill: '#06b6d4', label: 'P3 / Moderate-Low' }
}

function MapViewportController({ targetCenter, zoom }) {
  const map = useMap()
  useEffect(() => {
    if (targetCenter && targetCenter.length === 2) {
      map.flyTo(targetCenter, zoom, { duration: 0.7 })
    }
  }, [map, targetCenter, zoom])
  return null
}

function IncidentMarker({ incident, isFocused }) {
  const markerRef = useRef(null)
  const coords = incident.coordinates
  const colors = getIncidentColor(incident)

  useEffect(() => {
    if (isFocused && markerRef.current) {
      markerRef.current.openPopup()
    }
  }, [isFocused])

  if (!coords || coords.lat == null || coords.lon == null) {
    return null
  }

  const objectCounts = incident.object_counts || {}
  const objectSummary = Object.keys(objectCounts).length
    ? Object.entries(objectCounts)
        .map(([k, v]) => `${v} ${k}`)
        .join(', ')
    : '0 COCO objects detected'

  const dispatchList = incident.dispatch_recommendations?.length
    ? incident.dispatch_recommendations
    : incident.top_dispatch_action
      ? [incident.top_dispatch_action]
      : []

  return (
    <CircleMarker
      ref={markerRef}
      center={[Number(coords.lat), Number(coords.lon)]}
      radius={isFocused ? 13 : 10}
      pathOptions={{
        color: isFocused ? '#ffffff' : colors.stroke,
        weight: isFocused ? 3 : 2,
        fillColor: colors.fill,
        fillOpacity: 0.8,
      }}
    >
      <Popup maxWidth={290}>
        <div className="space-y-1.5 text-xs text-slate-200">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] font-bold text-cyan-300">
              {incident.id}
            </span>
            <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-orange-300">
              {incident.priority_score ?? '--'}/100
            </span>
          </div>
          <p className="font-semibold text-white">{incident.title}</p>
          <p className="text-[11px] text-slate-300">
            <strong>Triage:</strong> {incident.triage_tier || incident.status}
          </p>
          <p className="text-[11px] text-slate-300">
            <strong>Detected Objects:</strong> {objectSummary}
          </p>
          <p className="text-[11px] text-cyan-300">
            <strong>Provenance:</strong> {incident.coordinate_source || 'ZONE_APPROXIMATE'}
          </p>
          {dispatchList.length > 0 && (
            <div className="border-t border-slate-700 pt-1.5">
              <p className="text-[10px] font-semibold text-orange-300 uppercase">
                Recommended Dispatch
              </p>
              <ul className="mt-0.5 list-disc space-y-0.5 pl-3.5 text-[11px] text-slate-300">
                {dispatchList.slice(0, 2).map((act, idx) => (
                  <li key={idx}>{act}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </Popup>
    </CircleMarker>
  )
}

export default function ChennaiMap({
  regionalContext,
  regions = [],
  zones = [],
  incidents = [],
  selectedCity = 'Chennai',
  onSelectCity,
  focusedIncidentId = null,
}) {
  const corridors = zones.length > 0 ? zones : FALLBACK_CORRIDORS
  const analyzedIncidents = incidents.filter(
    (inc) =>
      inc.data_classification === 'AI_PIPELINE_ASSESSMENT' &&
      inc.coordinates?.lat != null &&
      inc.coordinates?.lon != null
  )

  const focusedIncident = analyzedIncidents.find((i) => i.id === focusedIncidentId)
  const activeRegion =
    regions.find((r) => r.city === selectedCity) ||
    regions[0] || {
      country: regionalContext?.country || 'India',
      state: regionalContext?.state || 'Tamil Nadu',
      city: regionalContext?.city || 'Chennai',
      center_lat: regionalContext?.center?.lat || CHENNAI_CENTER[0],
      center_lon: regionalContext?.center?.lon || CHENNAI_CENTER[1],
      status: 'active_demo',
    }

  const targetCenter = focusedIncident
    ? [Number(focusedIncident.coordinates.lat), Number(focusedIncident.coordinates.lon)]
    : [Number(activeRegion.center_lat), Number(activeRegion.center_lon)]
  const targetZoom = focusedIncident ? 13 : 11

  return (
    <section className="flex flex-col rounded-xl border border-cyan-500/20 bg-[#0b152c] p-5 shadow-lg">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-cyan-400" />
            <h2 className="text-base font-semibold text-white">
              Interactive Chennai Geospatial Map
            </h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            OpenStreetMap WGS84 view with analyzed incident markers, coordinate provenance, and reference corridors.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {regions.map((reg) => {
            const isSelected = reg.city === activeRegion.city && !focusedIncident
            return (
              <button
                key={`${reg.state}-${reg.city}`}
                type="button"
                onClick={() => onSelectCity && onSelectCity(reg.city)}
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

      {/* Map Legend */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-300">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-red-500" />
            P1 / Critical
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
            P2 / High
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />
            P3 / Moderate-Low
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-dashed border-cyan-400 bg-cyan-500/15" />
            Reference Corridor / Staging Hub
          </span>
        </div>
        <span className="font-mono text-cyan-300">
          Analyzed Pins: {analyzedIncidents.length}
        </span>
      </div>

      {/* Leaflet Interactive Map */}
      <div className="mt-3 h-96 w-full overflow-hidden rounded-xl border border-cyan-500/25 bg-[#060d1c]">
        <MapContainer
          center={CHENNAI_CENTER}
          zoom={11}
          scrollWheelZoom={true}
          className="h-full w-full"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            className="geores-map-tiles"
          />

          <MapViewportController targetCenter={targetCenter} zoom={targetZoom} />

          {/* Pre-mapped Chennai flood-monitoring corridors & relief staging hubs */}
          {corridors.map((corridor) => (
            <CircleMarker
              key={corridor.zone_name}
              center={[corridor.centroid_lat, corridor.centroid_lon]}
              radius={16}
              pathOptions={{
                color: '#22d3ee',
                weight: 1.5,
                dashArray: '4 4',
                fillColor: '#06b6d4',
                fillOpacity: 0.12,
              }}
            >
              <Popup maxWidth={260}>
                <div className="space-y-1 text-xs text-slate-200">
                  <span className="inline-block rounded border border-cyan-400/35 bg-cyan-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-cyan-300 uppercase">
                    Reference Corridor / Staging Hub
                  </span>
                  <p className="font-semibold text-white">{corridor.zone_name}</p>
                  <p className="text-[11px] text-slate-300">{corridor.drainage_context}</p>
                  <p className="text-[11px] text-orange-300">
                    <strong>Staging:</strong> {corridor.staging_zone_guidance}
                  </p>
                  <p className="font-mono text-[10px] text-slate-400">
                    WGS84: {corridor.centroid_lat.toFixed(4)}&deg; N, {corridor.centroid_lon.toFixed(4)}&deg; E
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          ))}

          {/* Analyzed 5-Agent Incident Markers */}
          {analyzedIncidents.map((inc) => (
            <IncidentMarker
              key={inc.id}
              incident={inc}
              isFocused={inc.id === focusedIncidentId}
            />
          ))}
        </MapContainer>
      </div>

      {/* Footer Info */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <Layers className="h-3.5 w-3.5 text-cyan-400" />
          Click any incident in the Incident Feed below to focus its marker on the map.
        </span>
        <span className="inline-flex items-center gap-1 text-slate-300">
          <MapPin className="h-3.5 w-3.5 text-orange-400" />
          Default Centre: 13.0827&deg; N, 80.2707&deg; E (WGS84)
        </span>
      </div>
    </section>
  )
}
