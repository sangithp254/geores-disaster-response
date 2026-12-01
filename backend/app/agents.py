"""
Five-Agent Disaster Intelligence Orchestration for GeoRes.
Regional Context: India -> Tamil Nadu -> Chennai.

Sequential pipeline:
  1. Detection & Perception Agent (YOLO26 + Gemini AI_IMAGE_INTERPRETATION)
  2. Structural & Flood Damage Assessment Agent
  3. Geospatial & Terrain Context Agent (EXIF_VERIFIED or ZONE_APPROXIMATE)
  4. Triage & Priority Scoring Agent (0-100 score + P1/P2/P3 tier)
  5. Tactical Response & Resource Planning Agent (Chennai dispatch & contacts)

All schemas use Pydantic v2 for typed, auditable outputs. Never fabricates
object detections, exact street addresses, or live official telemetry.
"""

from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from .gemini_analyzer import GeminiConfigError, analyze_disaster_image
from .image_metadata import extract_image_metadata
from .yolo_detector import detect_image, detect_video

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
INCIDENTS_FILE = DATA_DIR / "incidents_store.json"

DEFAULT_CHENNAI_ZONE = "Adyar River Basin"

CHENNAI_ZONES: dict[str, dict[str, Any]] = {
    "Adyar River Basin": {
        "zone_name": "Adyar River Basin",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "centroid_lat": 13.0125,
        "centroid_lon": 80.2355,
        "drainage_context": (
            "Adyar River floodplain corridor (Saidapet–Guindy–Kotturpuram–Adyar estuary). "
            "Sensitive to Chembarambakkam surplus discharge and tidal outfall backwater."
        ),
        "flood_sensitivity_pts": 8,
        "staging_zone_guidance": "Higher-elevation municipal transit staging along Guindy–Adyar arterial corridor",
    },
    "Velachery / Perungudi Low-Lying Corridor": {
        "zone_name": "Velachery / Perungudi Low-Lying Corridor",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "centroid_lat": 12.9765,
        "centroid_lon": 80.2212,
        "drainage_context": (
            "Pallikaranai marshland basin and South Buckingham Canal link. "
            "Prone to prolonged Northeast Monsoon urban waterlogging and sheet flow."
        ),
        "flood_sensitivity_pts": 10,
        "staging_zone_guidance": "Elevated arterial staging along Velachery–Taramani / OMR high-ground corridor",
    },
    "Ennore / Thiruvottiyur Creek": {
        "zone_name": "Ennore / Thiruvottiyur Creek",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "centroid_lat": 13.2145,
        "centroid_lon": 80.3208,
        "drainage_context": (
            "Kosasthalaiyar River mouth, Ennore Creek tidal wetlands, and North Chennai "
            "coastal industrial belt exposed to cyclonic storm surge and creek overflow."
        ),
        "flood_sensitivity_pts": 9,
        "staging_zone_guidance": "Inland high-ground relief staging west of Tiruvottiyur High Road",
    },
    "Ambattur / Avadi Upper Catchment": {
        "zone_name": "Ambattur / Avadi Upper Catchment",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "centroid_lat": 13.1143,
        "centroid_lon": 80.1548,
        "drainage_context": (
            "Ambattur–Korattur–Retteri lake surplus chain draining east toward Cooum and "
            "North Chennai basins during intense rainfall spells."
        ),
        "flood_sensitivity_pts": 7,
        "staging_zone_guidance": "Elevated institutional grounds along MTH Road / Ambattur Industrial Estate rim",
    },
    "Marina / Cooum Coastal Strip": {
        "zone_name": "Marina / Cooum Coastal Strip",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "centroid_lat": 13.0604,
        "centroid_lon": 80.2824,
        "drainage_context": (
            "Cooum River mouth and Marina coastal frontage. Vulnerable to Bay of Bengal "
            "cyclonic gusts, high swell, and sandbar-delayed river discharge."
        ),
        "flood_sensitivity_pts": 8,
        "staging_zone_guidance": "Inland Triplicane–Chepauk elevated corridor away from beachfront surge zone",
    },
}

CHENNAI_EMERGENCY_CONTACTS = [
    {"label": "GCC Flood & Civic Helpline", "number": "1913", "agency": "Greater Chennai Corporation"},
    {"label": "TN State Emergency Helpline", "number": "1070", "agency": "TNSDMA State EOC"},
    {"label": "District Emergency Helpline", "number": "1077", "agency": "Chennai District EOC"},
    {"label": "Emergency Medical Ambulance", "number": "108", "agency": "108 EMRI"},
    {"label": "Fire & Rescue Services", "number": "101", "agency": "TN Fire & Rescue"},
]


# --- Pydantic v2 Audit Schemas ---

class AgentEnvelope(BaseModel):
    agent_id: str
    agent_name: str
    status: Literal["COMPLETED", "COMPLETED_WITH_WARNINGS"]
    execution_time_ms: float
    confidence: Literal["High", "Medium", "Low"]
    provenance: str
    summary: str
    findings: dict[str, Any]


class TriageFactor(BaseModel):
    factor: str
    points: int
    max_points: int
    rationale: str


class PipelineRunResponse(BaseModel):
    run_id: str
    incident_id: str
    data_classification: Literal["AI_PIPELINE_ASSESSMENT"] = "AI_PIPELINE_ASSESSMENT"
    source_file: str
    source_type: Literal["image", "video"]
    zone_selected: str
    total_execution_time_ms: float
    created_at_utc: str
    annotated_media_url: str | None = None
    annotated_frames: list[dict[str, Any]] = Field(default_factory=list)
    annotated_video_url: str | None = None
    priority_score: int
    triage_tier: Literal[
        "P1 - IMMEDIATE LIFE SAFETY",
        "P2 - URGENT INFRASTRUCTURE",
        "P3 - MONITOR",
    ]
    severity: Literal["CRITICAL", "HIGH", "MODERATE", "LOW"]
    coordinate_source: Literal["EXIF_VERIFIED", "ZONE_APPROXIMATE"]
    coordinates: dict[str, Any]
    agents: list[AgentEnvelope]
    scoring_breakdown: list[TriageFactor]
    dispatch_recommendations: list[str]
    emergency_contacts: list[dict[str, str]]
    detection_payload: dict[str, Any]
    gemini_payload: dict[str, Any] | None = None


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometres between two WGS84 points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def load_stored_incidents() -> list[dict[str, Any]]:
    """Load persisted 5-agent pipeline incidents from disk."""
    if not INCIDENTS_FILE.exists():
        return []
    try:
        data = json.loads(INCIDENTS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_pipeline_incident(run_result: PipelineRunResponse) -> dict[str, Any]:
    """Convert a completed 5-agent run into an incident record and persist it."""
    a1 = run_result.agents[0].findings
    a2 = run_result.agents[1].findings
    a3 = run_result.agents[2].findings
    a5 = run_result.agents[4].findings

    hazard_raw = str(a2.get("hazard_category", "Urban Flooding"))
    if "Cyclone" in hazard_raw:
        hazard_type = "Cyclone"
    elif "Rainfall" in hazard_raw:
        hazard_type = "Heavy Rainfall"
    else:
        hazard_type = "Urban Flooding"

    sev_map = {
        "CRITICAL": "Critical",
        "HIGH": "High",
        "MODERATE": "Moderate",
        "LOW": "Low",
    }

    dispatch_list = list(a5.get("dispatch_recommendations") or [])

    record = {
        "id": run_result.incident_id,
        "run_id": run_result.run_id,
        "data_classification": "AI_PIPELINE_ASSESSMENT",
        "title": f"{run_result.zone_selected} — {hazard_raw}",
        "hazard_type": hazard_type,
        "severity": sev_map.get(run_result.severity, "Low"),
        "region": f"{run_result.zone_selected}, Chennai",
        "zone_selected": run_result.zone_selected,
        "status": run_result.triage_tier,
        "priority_score": run_result.priority_score,
        "triage_tier": run_result.triage_tier,
        "coordinate_source": run_result.coordinate_source,
        "coordinates": run_result.coordinates,
        "source_file": run_result.source_file,
        "source_type": run_result.source_type,
        "total_detections": int(a1.get("total_detections", 0)),
        "object_counts": a1.get("object_counts") or {},
        "annotated_media_url": run_result.annotated_media_url,
        "drainage_context": a3.get("drainage_context"),
        "top_dispatch_action": dispatch_list[0] if dispatch_list else "",
        "dispatch_recommendations": dispatch_list,
        "summary": a2.get("structural_impact_summary") or run_result.agents[0].summary,
        "created_at_utc": run_result.created_at_utc,
    }

    existing = load_stored_incidents()
    existing.insert(0, record)
    # Keep up to 50 most recent pipeline runs in the local JSON store.
    INCIDENTS_FILE.write_text(
        json.dumps(existing[:50], indent=2),
        encoding="utf-8",
    )
    return record


# --- Individual Agents ---

def _run_agent_1_perception(
    file_path: Path,
    file_bytes: bytes,
    filename: str,
    source_type: Literal["image", "video"],
    mime_type: str,
    created_at_utc: str,
    existing_detection: dict[str, Any] | None,
    existing_gemini: dict[str, Any] | None,
) -> tuple[AgentEnvelope, dict[str, Any], dict[str, Any] | None, dict[str, Any]]:
    """Agent 1: Run or ingest YOLO26 detections and Gemini AI_IMAGE_INTERPRETATION."""
    t0 = time.perf_counter()
    warnings: list[str] = []

    if source_type == "image":
        metadata = extract_image_metadata(file_bytes, filename, mime_type)
    else:
        metadata = {
            "filename": filename,
            "mime_type": mime_type,
            "size_bytes": len(file_bytes),
            "size_kb": round(len(file_bytes) / 1024, 2),
            "location_status": "UNAVAILABLE_NO_GNSS",
            "coordinates": None,
        }

    if existing_detection:
        det_payload = existing_detection
    elif source_type == "image":
        det_payload = detect_image(file_path, filename, created_at_utc)
    else:
        det_payload = detect_video(file_path, filename)
        if "video_metadata" in det_payload:
            metadata["video_metadata"] = det_payload["video_metadata"]

    gemini_payload = existing_gemini
    gemini_note = "Not run for video input (image-only visual interpretation)."
    if source_type == "image" and gemini_payload is None:
        try:
            gemini_payload = analyze_disaster_image(file_bytes, mime_type)
            gemini_note = f"Completed via {gemini_payload.get('model_used')}"
        except GeminiConfigError as exc:
            gemini_note = f"Unavailable: {exc}"
            warnings.append(gemini_note)
        except Exception as exc:
            gemini_note = f"Gemini error: {exc}"
            warnings.append(gemini_note)
    elif gemini_payload is not None:
        gemini_note = f"Ingested existing {gemini_payload.get('model_used', 'Gemini')} assessment"

    detections = det_payload.get("detections", [])
    confs = [float(d["confidence"]) for d in detections if "confidence" in d]
    class_counts = det_payload.get("class_counts", {})
    relevant_counts = {
        k: v
        for k, v in class_counts.items()
        if k.lower() in {"person", "car", "truck", "bus", "motorcycle", "bicycle", "boat"}
    }

    cues: list[str] = []
    if detections:
        cues.append(
            f"YOLO detected {len(detections)} object(s): "
            + ", ".join(f"{v} {k}" for k, v in class_counts.items())
        )
    else:
        cues.append("YOLO detected 0 COCO objects above 25% confidence.")

    if gemini_payload and gemini_payload.get("assessment"):
        ass = gemini_payload["assessment"]
        cues.append(f"Gemini hazard category: {ass.get('primary_hazard_category')}")
        obs = ass.get("observed_elements", {})
        if obs.get("water_or_drainage_indicators"):
            cues.append(f"Water/drainage cue: {obs['water_or_drainage_indicators']}")
        if obs.get("road_access_status"):
            cues.append(f"Road access cue: {obs['road_access_status']}")

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    agent = AgentEnvelope(
        agent_id="agent_1",
        agent_name="Detection & Perception Agent",
        status="COMPLETED_WITH_WARNINGS" if warnings else "COMPLETED",
        execution_time_ms=elapsed_ms,
        confidence="High" if detections or gemini_payload else "Low",
        provenance=f"{det_payload.get('weights_file', 'yolo26n.pt')} ({det_payload.get('device', 'cpu')}) + Gemini ({gemini_note})",
        summary=cues[0] + (f" | {cues[1]}" if len(cues) > 1 else ""),
        findings={
            "total_detections": len(detections),
            "object_counts": class_counts,
            "disaster_relevant_counts": relevant_counts,
            "max_confidence": round(max(confs), 4) if confs else 0.0,
            "mean_confidence": round(sum(confs) / len(confs), 4) if confs else 0.0,
            "yolo_inference_ms": det_payload.get("inference_time_ms", 0.0),
            "frames_processed": det_payload.get("frames_processed", 1),
            "model_version": det_payload.get("weights_file", "yolo26n.pt"),
            "device": det_payload.get("device", "cpu"),
            "gemini_classification": gemini_payload.get("assessment_classification") if gemini_payload else None,
            "gemini_status_note": gemini_note,
            "visual_hazard_cues": cues,
        },
    )
    return agent, det_payload, gemini_payload, metadata


def _run_agent_2_damage(agent1: AgentEnvelope, gemini_payload: dict[str, Any] | None) -> AgentEnvelope:
    """Agent 2: Classify severity, waterlogging, blockage, and stranded-civilian signals."""
    t0 = time.perf_counter()
    f1 = agent1.findings
    relevant = f1.get("disaster_relevant_counts", {})
    people_count = int(relevant.get("person", 0))
    vehicle_count = sum(
        int(relevant.get(k, 0)) for k in ("car", "truck", "bus", "motorcycle", "bicycle")
    )
    boat_count = int(relevant.get("boat", 0))

    assessment = (gemini_payload or {}).get("assessment") or {}
    g_severity = str(assessment.get("severity_level", "")).upper()
    g_hazard = str(assessment.get("primary_hazard_category", "Uncertain / Unclear Imagery"))
    obs = assessment.get("observed_elements", {})
    road_status = str(obs.get("road_access_status", "Not Applicable / Unclear"))
    water_cues = str(obs.get("water_or_drainage_indicators", "No visual water indicators extracted."))

    # Strictly ground severity in Agent 1 evidence.
    if g_severity == "CRITICAL" or (g_severity == "HIGH" and (people_count > 0 or boat_count > 0)):
        severity: Literal["CRITICAL", "HIGH", "MODERATE", "LOW"] = "CRITICAL"
    elif g_severity == "HIGH" or (road_status == "Blocked / Impassable" and vehicle_count > 0):
        severity = "HIGH"
    elif g_severity == "MODERATE" or road_status == "Partially Obstructed / Waterlogged":
        severity = "MODERATE"
    elif boat_count > 0 and not assessment:
        severity = "MODERATE"
    else:
        severity = "LOW"

    if road_status == "Blocked / Impassable":
        blockage_risk = "High (Impassable)"
    elif road_status == "Partially Obstructed / Waterlogged":
        blockage_risk = "Moderate (Partially Obstructed)"
    elif vehicle_count > 0 and severity in ("CRITICAL", "HIGH"):
        blockage_risk = "Elevated (Vehicles in Hazard Area)"
    else:
        blockage_risk = "Low / Unconfirmed"

    if people_count > 0 and severity in ("CRITICAL", "HIGH"):
        stranded_signal = f"Potential stranded-civilian signal: {people_count} person(s) detected in {severity.lower()}-severity scene."
    elif people_count > 0:
        stranded_signal = f"{people_count} person(s) detected; visual severity is {severity.lower()}."
    else:
        stranded_signal = "No people detected by YOLO in sampled frame(s)."

    sparse_evidence = (f1.get("total_detections", 0) == 0 and not assessment) or (
        g_hazard in ("No Clear Disaster Hazard", "Uncertain / Unclear Imagery")
        and f1.get("total_detections", 0) == 0
    )

    uncertainty_reason = (
        assessment.get("uncertainty_notes")
        or (
            "Sparse visual disaster evidence (0 YOLO detections and no clear hazard cues); "
            "requires ground verification before escalation."
            if sparse_evidence
            else "Visual depth in metres cannot be measured reliably from a single uncalibrated camera frame."
        )
    )

    structural_summary = (
        assessment.get("hazard_summary")
        or f"YOLO-only inspection found {f1.get('total_detections', 0)} object(s) across {f1.get('frames_processed', 1)} frame(s)."
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    agent = AgentEnvelope(
        agent_id="agent_2",
        agent_name="Structural & Flood Damage Assessment Agent",
        status="COMPLETED_WITH_WARNINGS" if sparse_evidence else "COMPLETED",
        execution_time_ms=elapsed_ms,
        confidence="Low" if sparse_evidence else ("High" if assessment else "Medium"),
        provenance="Grounded strictly in Agent 1 YOLO counts + Gemini AI_IMAGE_INTERPRETATION",
        summary=f"Severity: {severity} | Road Risk: {blockage_risk} | {stranded_signal}",
        findings={
            "severity": severity,
            "hazard_category": g_hazard if assessment else ("Video Frame Scan" if f1.get("frames_processed", 1) > 1 else "Object Detection Scan"),
            "waterlogging_indicators": water_cues,
            "road_blockage_risk": blockage_risk,
            "stranded_civilian_signals": stranded_signal,
            "structural_impact_summary": structural_summary,
            "uncertainty_flag": sparse_evidence,
            "uncertainty_reason": uncertainty_reason,
        },
    )
    return agent


def _run_agent_3_geospatial(
    zone_name: str,
    metadata: dict[str, Any],
) -> AgentEnvelope:
    """Agent 3: Use EXIF GPS if present, otherwise fall back honestly to Chennai zone centroid."""
    t0 = time.perf_counter()
    zone_info = CHENNAI_ZONES.get(zone_name) or CHENNAI_ZONES[DEFAULT_CHENNAI_ZONE]
    resolved_zone = zone_info["zone_name"]

    exif_coords = metadata.get("coordinates")
    if metadata.get("location_status") == "GNSS_EXTRACTED_FROM_EXIF" and exif_coords:
        coord_source: Literal["EXIF_VERIFIED", "ZONE_APPROXIMATE"] = "EXIF_VERIFIED"
        lat = float(exif_coords["lat"])
        lon = float(exif_coords["lon"])
        dist_km = _haversine_km(lat, lon, zone_info["centroid_lat"], zone_info["centroid_lon"])
        coords = {
            "lat": lat,
            "lon": lon,
            "coordinate_system": "WGS84",
            "altitude_m": exif_coords.get("altitude_m"),
            "distance_to_zone_centroid_km": dist_km,
        }
        geo_summary = (
            f"EXIF GPS verified at {lat:.4f}° N, {lon:.4f}° E "
            f"({dist_km} km from {resolved_zone} centroid)."
        )
        confidence: Literal["High", "Medium", "Low"] = "High"
    else:
        coord_source = "ZONE_APPROXIMATE"
        coords = {
            "lat": zone_info["centroid_lat"],
            "lon": zone_info["centroid_lon"],
            "coordinate_system": "WGS84",
            "approximate_zone": resolved_zone,
        }
        geo_summary = (
            f"No EXIF GNSS metadata found (UNAVAILABLE_NO_GNSS). Using approximate "
            f"centroid for {resolved_zone} ({zone_info['centroid_lat']:.4f}° N, "
            f"{zone_info['centroid_lon']:.4f}° E)."
        )
        confidence = "Medium"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    agent = AgentEnvelope(
        agent_id="agent_3",
        agent_name="Geospatial & Terrain Context Agent",
        status="COMPLETED",
        execution_time_ms=elapsed_ms,
        confidence=confidence,
        provenance=f"Metadata GNSS check + Chennai Basin Registry ({coord_source})",
        summary=geo_summary,
        findings={
            "coordinate_source": coord_source,
            "location_status": metadata.get("location_status", "UNAVAILABLE_NO_GNSS"),
            "coordinates": coords,
            "country": "India",
            "state": "Tamil Nadu",
            "city": "Chennai",
            "zone": resolved_zone,
            "drainage_context": zone_info["drainage_context"],
            "flood_sensitivity_pts": zone_info["flood_sensitivity_pts"],
            "staging_zone_guidance": zone_info["staging_zone_guidance"],
        },
    )
    return agent


def _run_agent_4_triage(
    agent1: AgentEnvelope,
    agent2: AgentEnvelope,
    agent3: AgentEnvelope,
) -> tuple[AgentEnvelope, int, Literal["P1 - IMMEDIATE LIFE SAFETY", "P2 - URGENT INFRASTRUCTURE", "P3 - MONITOR"], list[TriageFactor]]:
    """Agent 4: Calculate transparent 0-100 priority score and P1/P2/P3 triage tier."""
    t0 = time.perf_counter()
    relevant = agent1.findings.get("disaster_relevant_counts", {})
    people = int(relevant.get("person", 0))
    boats = int(relevant.get("boat", 0))
    vehicles = sum(int(relevant.get(k, 0)) for k in ("car", "truck", "bus", "motorcycle", "bicycle"))

    severity = agent2.findings.get("severity", "LOW")
    blockage = str(agent2.findings.get("road_blockage_risk", "Low"))
    zone_pts = int(agent3.findings.get("flood_sensitivity_pts", 7))

    # 1. Life-safety exposure (0-35)
    if severity in ("CRITICAL", "HIGH") and (people > 0 or boats > 0):
        life_pts = min(35, 20 + people * 5 + boats * 8)
        life_rationale = f"{people} person(s) and {boats} boat(s) in {severity} hazard scene."
    elif people > 0 or boats > 0:
        life_pts = min(20, people * 4 + boats * 6)
        life_rationale = f"{people} person(s) and {boats} boat(s) detected; severity is {severity}."
    else:
        life_pts = 0
        life_rationale = "No people or rescue boats detected in sampled frames."

    # 2. Flood / structural severity (0-35)
    sev_scores = {"CRITICAL": 35, "HIGH": 26, "MODERATE": 16, "LOW": 5}
    sev_pts = sev_scores.get(severity, 5)
    sev_rationale = f"Agent 2 classified overall visual severity as {severity}."

    # 3. Access blockage & vehicles (0-20)
    if "High" in blockage:
        access_pts = min(20, 14 + min(6, vehicles * 2))
    elif "Moderate" in blockage or "Elevated" in blockage:
        access_pts = min(15, 9 + min(6, vehicles * 2))
    elif vehicles > 0:
        access_pts = min(8, vehicles * 2)
    else:
        access_pts = 0
    access_rationale = f"Road risk '{blockage}' with {vehicles} vehicle(s) detected."

    # 4. Chennai zone flood sensitivity (0-10)
    zone_rationale = f"Chennai corridor baseline flood sensitivity for {agent3.findings.get('zone')}."

    breakdown = [
        TriageFactor(factor="Exposed People & Boats (Life Safety)", points=life_pts, max_points=35, rationale=life_rationale),
        TriageFactor(factor="Flood & Structural Severity", points=sev_pts, max_points=35, rationale=sev_rationale),
        TriageFactor(factor="Access Blockage & Vehicle Impact", points=access_pts, max_points=20, rationale=access_rationale),
        TriageFactor(factor="Chennai Corridor Flood Sensitivity", points=zone_pts, max_points=10, rationale=zone_rationale),
    ]

    score = max(0, min(100, sum(f.points for f in breakdown)))
    if score >= 70 or (severity == "CRITICAL" and (people > 0 or boats > 0)):
        tier: Literal["P1 - IMMEDIATE LIFE SAFETY", "P2 - URGENT INFRASTRUCTURE", "P3 - MONITOR"] = "P1 - IMMEDIATE LIFE SAFETY"
    elif score >= 40:
        tier = "P2 - URGENT INFRASTRUCTURE"
    else:
        tier = "P3 - MONITOR"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    agent = AgentEnvelope(
        agent_id="agent_4",
        agent_name="Triage & Priority Scoring Agent",
        status="COMPLETED",
        execution_time_ms=elapsed_ms,
        confidence=agent2.confidence,
        provenance="Transparent weighted scoring (0-100) from Agents 1-3",
        summary=f"Priority Score: {score}/100 ({tier})",
        findings={
            "priority_score": score,
            "triage_tier": tier,
            "scoring_breakdown": [b.model_dump() for b in breakdown],
        },
    )
    return agent, score, tier, breakdown


def _run_agent_5_response(
    agent2: AgentEnvelope,
    agent3: AgentEnvelope,
    triage_tier: str,
    priority_score: int,
) -> tuple[AgentEnvelope, list[str]]:
    """Agent 5: Generate Chennai zone-specific dispatch recommendations and official contacts."""
    t0 = time.perf_counter()
    zone = agent3.findings.get("zone", DEFAULT_CHENNAI_ZONE)
    staging = agent3.findings.get("staging_zone_guidance", "Nearest elevated municipal relief staging zone")
    severity = agent2.findings.get("severity", "LOW")
    blockage = str(agent2.findings.get("road_blockage_risk", "Low"))
    hazard = str(agent2.findings.get("hazard_category", "Urban Flooding"))

    recs: list[str] = []
    if triage_tier == "P1 - IMMEDIATE LIFE SAFETY" or severity == "CRITICAL":
        recs.append(
            f"Alert NDRF / TN SDRF inflatable boat rescue unit for {zone} (priority score {priority_score}/100)."
        )
        recs.append(
            f"Pre-position 108 EMRI ambulance and TN Fire & Rescue (101) near {staging}."
        )
    elif triage_tier == "P2 - URGENT INFRASTRUCTURE":
        recs.append(
            f"Dispatch Greater Chennai Corporation (GCC) field engineering team to {zone} for rapid drainage inspection."
        )
        recs.append(
            f"Place 108 ambulance standby at nearest dry approach to {staging}."
        )
    else:
        recs.append(
            f"Continue periodic visual & hydrological monitoring for {zone}; escalate via 1913 if water level rises."
        )

    if any(word in hazard.lower() or word in str(agent2.findings.get("waterlogging_indicators", "")).lower() for word in ("flood", "water", "rain", "drain")):
        recs.append(
            f"Deploy GCC high-capacity motor de-watering pumps at low-lying outlets in {zone}."
        )

    if "High" in blockage or "Moderate" in blockage or "Elevated" in blockage:
        recs.append(
            f"Coordinate Greater Chennai Traffic Police arterial diversion and barricade submerged stretches in {zone}."
        )

    if agent2.findings.get("uncertainty_flag"):
        recs.append(
            "Verify scene with an on-site field scout or higher-resolution geotagged photo before committing heavy assets."
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    agent = AgentEnvelope(
        agent_id="agent_5",
        agent_name="Tactical Response & Resource Planning Agent",
        status="COMPLETED",
        execution_time_ms=elapsed_ms,
        confidence=agent2.confidence,
        provenance="Recommended action plan (non-official AI advisory) + verified Chennai helplines",
        summary=f"Generated {len(recs)} dispatch recommendation(s) for {zone}.",
        findings={
            "plan_classification": "RECOMMENDED_ACTION_PLAN",
            "zone": zone,
            "staging_zone_guidance": staging,
            "dispatch_recommendations": recs,
            "emergency_contacts": CHENNAI_EMERGENCY_CONTACTS,
        },
    )
    return agent, recs


def run_five_agent_pipeline(
    file_path: Path,
    file_bytes: bytes,
    filename: str,
    source_type: Literal["image", "video"],
    mime_type: str,
    zone: str | None = None,
    existing_detection: dict[str, Any] | None = None,
    existing_gemini: dict[str, Any] | None = None,
) -> PipelineRunResponse:
    """Execute Agents 1 -> 5 sequentially and persist the resulting incident."""
    t_total = time.perf_counter()
    created_at_utc = datetime.now(timezone.utc).isoformat()
    run_id = f"RUN-{uuid4().hex[:8].upper()}"
    incident_id = f"INC-CHN-{uuid4().hex[:6].upper()}"
    selected_zone = zone if zone in CHENNAI_ZONES else DEFAULT_CHENNAI_ZONE

    agent1, det_payload, gemini_payload, metadata = _run_agent_1_perception(
        file_path=file_path,
        file_bytes=file_bytes,
        filename=filename,
        source_type=source_type,
        mime_type=mime_type,
        created_at_utc=created_at_utc,
        existing_detection=existing_detection,
        existing_gemini=existing_gemini,
    )
    agent2 = _run_agent_2_damage(agent1, gemini_payload)
    agent3 = _run_agent_3_geospatial(selected_zone, metadata)
    agent4, score, tier, breakdown = _run_agent_4_triage(agent1, agent2, agent3)
    agent5, dispatch_recs = _run_agent_5_response(
        agent2=agent2,
        agent3=agent3,
        triage_tier=tier,
        priority_score=score,
    )

    total_ms = round((time.perf_counter() - t_total) * 1000.0, 2)

    response = PipelineRunResponse(
        run_id=run_id,
        incident_id=incident_id,
        source_file=filename,
        source_type=source_type,
        zone_selected=selected_zone,
        total_execution_time_ms=total_ms,
        created_at_utc=created_at_utc,
        annotated_media_url=det_payload.get("annotated_media_url"),
        annotated_frames=det_payload.get("annotated_frames", []),
        annotated_video_url=det_payload.get("annotated_video_url"),
        priority_score=score,
        triage_tier=tier,
        severity=agent2.findings["severity"],
        coordinate_source=agent3.findings["coordinate_source"],
        coordinates=agent3.findings["coordinates"],
        agents=[agent1, agent2, agent3, agent4, agent5],
        scoring_breakdown=breakdown,
        dispatch_recommendations=dispatch_recs,
        emergency_contacts=CHENNAI_EMERGENCY_CONTACTS,
        detection_payload=det_payload,
        gemini_payload=gemini_payload,
    )

    save_pipeline_incident(response)
    return response
