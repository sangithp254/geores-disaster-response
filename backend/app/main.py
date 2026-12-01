"""
GeoRes Backend API
Product: GeoRes — Geospatial Intelligence & Disaster Response
Regional Context: India -> Tamil Nadu -> Chennai (expandable to other Indian states/cities)

Stage 4 adds Five-Agent Disaster Intelligence Orchestration (POST /api/pipeline/run),
persistent pipeline incident storage (GET /api/incidents), and Chennai corridor zones
(GET /api/zones) while preserving all Stage 1-3 endpoints.
"""

import asyncio
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .agents import (
    CHENNAI_ZONES,
    DEFAULT_CHENNAI_ZONE,
    load_stored_incidents,
    run_five_agent_pipeline,
)
from .gemini_analyzer import (
    MODEL_NAME,
    GeminiConfigError,
    analyze_disaster_image,
    is_gemini_configured,
)
from .image_metadata import extract_image_metadata
from .yolo_detector import MEDIA_DIR, detect_image, detect_video, get_yolo_status

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/tiff",
}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}

ALLOWED_VIDEO_TYPES = {
    "video/mp4",
    "video/avi",
    "video/x-msvideo",
    "video/msvideo",
    "video/quicktime",
}
ALLOWED_VIDEO_EXTS = {".mp4", ".avi", ".mov"}

MAX_IMAGE_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_VIDEO_BYTES = 50 * 1024 * 1024  # 50 MB

# In-memory Stage 2, 3, and 4 status caches (non-fabricated runtime records).
LATEST_ANALYSIS_SUMMARY: dict[str, Any] | None = None
LATEST_DETECTION_SUMMARY: dict[str, Any] | None = None
LATEST_PIPELINE_SUMMARY: dict[str, Any] | None = None
DETECTION_RECORDS: list[dict[str, Any]] = []

app = FastAPI(
    title="GeoRes API",
    description="Geospatial Intelligence & Disaster Response API (India / Tamil Nadu / Chennai)",
    version="0.4.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve annotated YOLO images and videos via /api/media (proxied cleanly by Vite).
app.mount("/api/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")


class UnitsConfig(BaseModel):
    distance: str = "kilometres (km)"
    elevation_depth: str = "metres (m)"
    temperature: str = "Celsius (°C)"
    rainfall: str = "millimetres (mm)"


class RegionNode(BaseModel):
    country: str
    state: str
    city: str
    status: Literal["active_demo", "planned"]
    coordinate_system: str = "WGS84 (EPSG:4326)"
    center_lat: float
    center_lon: float
    notes: str


# Expandable registry for Indian states and cities.
# Default active demonstration region: India -> Tamil Nadu -> Chennai.
SUPPORTED_REGIONS: list[RegionNode] = [
    RegionNode(
        country="India",
        state="Tamil Nadu",
        city="Chennai",
        status="active_demo",
        center_lat=13.0827,
        center_lon=80.2707,
        notes="Primary demonstration region focused on urban flooding, cyclones, and heavy rainfall.",
    ),
    RegionNode(
        country="India",
        state="Tamil Nadu",
        city="Cuddalore",
        status="planned",
        center_lat=11.7480,
        center_lon=79.7714,
        notes="Future coastal cyclone and flood expansion target (not yet active).",
    ),
    RegionNode(
        country="India",
        state="Odisha",
        city="Bhubaneswar",
        status="planned",
        center_lat=20.2961,
        center_lon=85.8245,
        notes="Future eastern cyclone corridor expansion target (not yet active).",
    ),
]

# Clearly labelled DEMONSTRATION incidents — no invented facilities or live official alerts.
DEMONSTRATION_INCIDENTS = [
    {
        "id": "DEMO-CHN-001",
        "data_classification": "DEMONSTRATION",
        "title": "Northeast Monsoon Urban Waterlogging Scenario",
        "hazard_type": "Urban Flooding",
        "severity": "High",
        "region": "Chennai (Low-lying Basin Zone)",
        "status": "Simulated Scenario",
        "estimated_depth_m": 0.85,
        "affected_corridor_km": 4.2,
        "ambient_temp_c": 26.5,
        "summary": "Sample scenario representing stormwater accumulation along arterial roads during intense Northeast Monsoon rainfall.",
    },
    {
        "id": "DEMO-CHN-002",
        "data_classification": "DEMONSTRATION",
        "title": "Bay of Bengal Cyclonic Wind & Coastal Surge Drill",
        "hazard_type": "Cyclone",
        "severity": "Critical",
        "region": "Chennai (Coastal Belt)",
        "status": "Simulated Scenario",
        "estimated_depth_m": 1.4,
        "affected_corridor_km": 12.5,
        "ambient_temp_c": 25.8,
        "summary": "Sample command-centre scenario for pre-landfall wind impact assessment and coastal inundation monitoring.",
    },
    {
        "id": "DEMO-CHN-003",
        "data_classification": "DEMONSTRATION",
        "title": "Heavy Rainfall Reservoir & Canal Overflow Watch",
        "hazard_type": "Heavy Rainfall",
        "severity": "Moderate",
        "region": "Chennai (Suburban Catchment)",
        "status": "Simulated Scenario",
        "estimated_depth_m": 0.45,
        "affected_corridor_km": 6.0,
        "ambient_temp_c": 27.1,
        "summary": "Sample hydrological monitoring scenario tracking runoff across urban drainage channels.",
    },
    {
        "id": "DEMO-CHN-004",
        "data_classification": "DEMONSTRATION",
        "title": "Post-Rain Subsurface & Arterial Road Damage Survey",
        "hazard_type": "Urban Flooding",
        "severity": "Low",
        "region": "Chennai (Inner Transit Ring)",
        "status": "Awaiting Imagery",
        "estimated_depth_m": 0.25,
        "affected_corridor_km": 2.1,
        "ambient_temp_c": 28.0,
        "summary": "Sample post-event infrastructure inspection slot awaiting aerial or drone image upload.",
    },
]

# Indian disaster management and Earth observation reference integrations.
INDIAN_AGENCY_INTEGRATIONS = [
    {
        "agency": "IMD",
        "full_name": "India Meteorological Department",
        "role": "Rainfall, cyclone track & weather advisories",
        "connection_status": "Not Connected",
        "data_classification": "LIVE_FEED_PLACEHOLDER",
    },
    {
        "agency": "TNSDMA",
        "full_name": "Tamil Nadu State Disaster Management Authority",
        "role": "State emergency coordination & preparedness bulletins",
        "connection_status": "Not Connected",
        "data_classification": "LIVE_FEED_PLACEHOLDER",
    },
    {
        "agency": "NDMA",
        "full_name": "National Disaster Management Authority",
        "role": "National disaster protocols & multi-state response standards",
        "connection_status": "Not Connected",
        "data_classification": "LIVE_FEED_PLACEHOLDER",
    },
    {
        "agency": "INCOIS",
        "full_name": "Indian National Centre for Ocean Information Services",
        "role": "Coastal storm surge, wave height & ocean alerts",
        "connection_status": "Not Connected",
        "data_classification": "LIVE_FEED_PLACEHOLDER",
    },
    {
        "agency": "ISRO / NRSC",
        "full_name": "Indian Space Research Organisation / National Remote Sensing Centre",
        "role": "Bhuvan satellite imagery & flood inundation layers",
        "connection_status": "Not Connected",
        "data_classification": "LIVE_FEED_PLACEHOLDER",
    },
]


def _classify_upload_kind(filename: str, content_type: str | None) -> Literal["image", "video"]:
    """Determine whether an uploaded file is a supported image or video."""
    ext = Path(filename).suffix.lower()
    ctype = (content_type or "").lower()

    if ctype in ALLOWED_IMAGE_TYPES or ext in ALLOWED_IMAGE_EXTS:
        return "image"
    if ctype in ALLOWED_VIDEO_TYPES or ext in ALLOWED_VIDEO_EXTS:
        return "video"

    raise HTTPException(
        status_code=400,
        detail=(
            f"Unsupported file '{filename}' ({content_type}). "
            "Supported images: JPEG, PNG, WebP, TIFF. Supported videos: MP4, AVI, MOV."
        ),
    )


async def _validate_and_store_image(file: UploadFile) -> tuple[bytes, str, str, dict[str, Any]]:
    """Validate uploaded image bytes, save to uploads/, and extract EXIF/GNSS metadata."""
    safe_name = Path(file.filename or "upload.bin").name
    kind = _classify_upload_kind(safe_name, file.content_type)
    if kind != "image":
        raise HTTPException(
            status_code=400,
            detail="This endpoint requires an image file (JPEG, PNG, WebP, or TIFF). Use /api/imagery/detect for videos.",
        )

    content = await file.read()
    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if size_bytes > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Image file exceeds the 15 MB upload limit.",
        )

    try:
        metadata = extract_image_metadata(content, safe_name, file.content_type or "image/jpeg")
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"File could not be decoded as a valid image: {exc}",
        ) from exc

    stored_name = f"{uuid4().hex[:10]}_{safe_name}"
    target_path = UPLOAD_DIR / stored_name
    target_path.write_bytes(content)

    return content, stored_name, safe_name, metadata


@app.get("/api/health")
def health_check():
    """Health endpoint verifying the FastAPI service, Gemini, YOLO, and 5-agent readiness."""
    return {
        "status": "ok",
        "service": "GeoRes Backend API",
        "version": "0.4.0",
        "gemini_configured": is_gemini_configured(),
        "gemini_model": MODEL_NAME,
        "yolo": get_yolo_status(),
        "pipeline_agents": 5,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "default_region": {
            "country": "India",
            "state": "Tamil Nadu",
            "city": "Chennai",
        },
    }


@app.get("/api/regions")
def list_regions():
    """Return configured Indian states and cities (active demo + planned expansion)."""
    return {
        "default_country": "India",
        "default_state": "Tamil Nadu",
        "default_city": "Chennai",
        "units": UnitsConfig().model_dump(),
        "regions": [region.model_dump() for region in SUPPORTED_REGIONS],
    }


@app.get("/api/zones")
def list_chennai_zones():
    """Return Chennai flood & drainage corridors for Stage 4/5 geospatial context."""
    return {
        "default_zone": DEFAULT_CHENNAI_ZONE,
        "zones": list(CHENNAI_ZONES.values()),
    }


@app.get("/api/incidents")
def list_incidents():
    """Return persisted 5-agent pipeline incidents alongside clearly labelled demo scenarios."""
    pipeline_incidents = load_stored_incidents()
    return {
        "pipeline_count": len(pipeline_incidents),
        "demonstration_count": len(DEMONSTRATION_INCIDENTS),
        "pipeline_incidents": pipeline_incidents,
        "demonstration_incidents": DEMONSTRATION_INCIDENTS,
        "incidents": pipeline_incidents + DEMONSTRATION_INCIDENTS,
    }


@app.get("/api/export/csv")
def export_incidents_csv():
    """Export all analyzed 5-agent pipeline incidents as a downloadable CSV file."""
    pipeline_incidents = load_stored_incidents()
    output = io.StringIO()
    fieldnames = [
        "incident_id",
        "run_id",
        "data_classification",
        "title",
        "hazard_type",
        "severity",
        "priority_score",
        "triage_tier",
        "zone_selected",
        "coordinate_source",
        "latitude",
        "longitude",
        "total_detections",
        "object_counts",
        "dispatch_recommendations",
        "source_file",
        "source_type",
        "created_at_utc",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for inc in pipeline_incidents:
        coords = inc.get("coordinates") or {}
        dispatch = inc.get("dispatch_recommendations") or (
            [inc["top_dispatch_action"]] if inc.get("top_dispatch_action") else []
        )
        writer.writerow(
            {
                "incident_id": inc.get("id", ""),
                "run_id": inc.get("run_id", ""),
                "data_classification": inc.get("data_classification", "AI_PIPELINE_ASSESSMENT"),
                "title": inc.get("title", ""),
                "hazard_type": inc.get("hazard_type", ""),
                "severity": inc.get("severity", ""),
                "priority_score": inc.get("priority_score", ""),
                "triage_tier": inc.get("triage_tier", ""),
                "zone_selected": inc.get("zone_selected", inc.get("region", "")),
                "coordinate_source": inc.get("coordinate_source", ""),
                "latitude": coords.get("lat", ""),
                "longitude": coords.get("lon", ""),
                "total_detections": inc.get("total_detections", 0),
                "object_counts": json.dumps(inc.get("object_counts") or {}),
                "dispatch_recommendations": " | ".join(dispatch),
                "source_file": inc.get("source_file", ""),
                "source_type": inc.get("source_type", ""),
                "created_at_utc": inc.get("created_at_utc", ""),
            }
        )

    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="geores_incidents.csv"',
        },
    )


@app.get("/api/export/geojson")
def export_incidents_geojson():
    """Export all analyzed 5-agent pipeline incidents as a GeoJSON FeatureCollection."""
    pipeline_incidents = load_stored_incidents()
    features: list[dict[str, Any]] = []

    for inc in pipeline_incidents:
        coords = inc.get("coordinates") or {}
        lat = coords.get("lat")
        lon = coords.get("lon")
        geometry = (
            {
                "type": "Point",
                "coordinates": [float(lon), float(lat)],
            }
            if lat is not None and lon is not None
            else None
        )
        dispatch = inc.get("dispatch_recommendations") or (
            [inc["top_dispatch_action"]] if inc.get("top_dispatch_action") else []
        )
        features.append(
            {
                "type": "Feature",
                "id": inc.get("id"),
                "geometry": geometry,
                "properties": {
                    "incident_id": inc.get("id"),
                    "run_id": inc.get("run_id"),
                    "data_classification": inc.get("data_classification"),
                    "title": inc.get("title"),
                    "hazard_type": inc.get("hazard_type"),
                    "severity": inc.get("severity"),
                    "priority_score": inc.get("priority_score"),
                    "triage_tier": inc.get("triage_tier"),
                    "zone_selected": inc.get("zone_selected", inc.get("region")),
                    "coordinate_source": inc.get("coordinate_source"),
                    "coordinate_system": "WGS84",
                    "total_detections": inc.get("total_detections", 0),
                    "object_counts": inc.get("object_counts") or {},
                    "dispatch_recommendations": dispatch,
                    "source_file": inc.get("source_file"),
                    "source_type": inc.get("source_type"),
                    "created_at_utc": inc.get("created_at_utc"),
                },
            }
        )

    payload = {
        "type": "FeatureCollection",
        "name": "GeoRes_Chennai_Incidents",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_features": len(features),
        "features": features,
    }
    return JSONResponse(
        content=payload,
        media_type="application/geo+json",
        headers={
            "Content-Disposition": 'attachment; filename="geores_incidents.geojson"',
        },
    )


@app.get("/api/detections")
def list_detection_records():
    """Return stored YOLO detection records from the current server session."""
    return {
        "total_records": len(DETECTION_RECORDS),
        "records": DETECTION_RECORDS[-100:],
    }


@app.get("/api/dashboard/overview")
def dashboard_overview():
    """
    Dashboard overview payload.
    Combines real 5-agent pipeline runs (AI_PIPELINE_ASSESSMENT) with clearly labelled
    DEMONSTRATION scenarios and reflects real backend Gemini + YOLO + Pipeline state.
    """
    gemini_ready = is_gemini_configured()
    yolo_info = get_yolo_status()
    pipeline_incidents = load_stored_incidents()
    combined_incidents = pipeline_incidents + DEMONSTRATION_INCIDENTS

    peak_priority = max(
        (int(item.get("priority_score", 0)) for item in pipeline_incidents),
        default=None,
    )

    return {
        "product": "GeoRes",
        "subtitle": "Geospatial Intelligence & Disaster Response",
        "regional_context": {
            "country": "India",
            "state": "Tamil Nadu",
            "city": "Chennai",
            "coordinate_system": "WGS84",
            "center": {"lat": 13.0827, "lon": 80.2707},
            "units": UnitsConfig().model_dump(),
        },
        "data_notice": {
            "demonstration_data": "Sample metrics and scenarios labelled DEMONSTRATION are static reference data.",
            "pipeline_data": "Incidents labelled AI_PIPELINE_ASSESSMENT come from your real 5-agent uploads.",
            "live_data": "Official IMD, TNSDMA, NDMA, INCOIS, and ISRO/NRSC feeds are not connected yet.",
        },
        "statistics": {
            "data_classification": "MIXED_RUNTIME_AND_DEMO",
            "items": [
                {
                    "id": "pipeline-runs",
                    "label": "5-Agent Analyzed Runs",
                    "value": str(len(pipeline_incidents)),
                    "detail": (
                        f"Peak Triage Score: {peak_priority}/100"
                        if peak_priority is not None
                        else "Upload media to run pipeline"
                    ),
                    "classification": "AI_PIPELINE_ASSESSMENT",
                },
                {
                    "id": "demo-scenarios",
                    "label": "Chennai Demo Scenarios",
                    "value": str(len(DEMONSTRATION_INCIDENTS)),
                    "detail": "Urban Flood, Cyclone, Rainfall",
                    "classification": "DEMONSTRATION",
                },
                {
                    "id": "priority-radius",
                    "label": "Monitoring Radius",
                    "value": "45 km",
                    "detail": "Chennai Metro & Coastal Zone",
                    "classification": "DEMONSTRATION",
                },
                {
                    "id": "ambient-temp",
                    "label": "Reference Temp",
                    "value": "27.0 °C",
                    "detail": "Sample Monsoon Condition",
                    "classification": "DEMONSTRATION",
                },
            ],
        },
        "incidents": combined_incidents,
        "agency_integrations": INDIAN_AGENCY_INTEGRATIONS,
        "ai_analysis_status": {
            "engine_state": (
                f"5-Agent Ready ({MODEL_NAME} + {yolo_info['weights_file']})"
                if gemini_ready
                else f"YOLO + Agents Ready / Gemini Key Missing ({yolo_info['weights_file']})"
            ),
            "pipeline_ready": gemini_ready,
            "model": MODEL_NAME,
            "classification": "AI_IMAGE_INTERPRETATION",
            "yolo_status": yolo_info,
            "imagery_queue_count": len(list(UPLOAD_DIR.glob("*"))),
            "total_detection_records": len(DETECTION_RECORDS),
            "total_pipeline_runs": len(pipeline_incidents),
            "latest_analysis": LATEST_ANALYSIS_SUMMARY,
            "latest_detection": LATEST_DETECTION_SUMMARY,
            "latest_pipeline": LATEST_PIPELINE_SUMMARY,
            "note": (
                "Stage 4 active: 5-agent sequential orchestration combines YOLO26 detections, "
                "Gemini interpretation, Chennai basin context, triage scoring, and response planning."
            ),
        },
    }


@app.post("/api/imagery/upload")
async def upload_imagery(file: UploadFile = File(...)):
    """
    Store an uploaded image and extract EXIF/GNSS metadata without invoking AI models.
    """
    _, stored_name, safe_name, metadata = await _validate_and_store_image(file)
    return {
        "upload_id": stored_name,
        "original_filename": safe_name,
        "content_type": file.content_type,
        "size_bytes": metadata["size_bytes"],
        "size_kb": metadata["size_kb"],
        "metadata": metadata,
        "analysis_status": "STORED_METADATA_EXTRACTED",
        "ai_result": None,
        "message": (
            "Image stored and metadata extracted. Call /api/imagery/analyze, "
            "/api/imagery/detect, or /api/pipeline/run."
        ),
        "received_at_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/imagery/analyze")
async def analyze_imagery(file: UploadFile = File(...)):
    """
    Stage 2 Vertical Slice:
    1. Validate and store uploaded image.
    2. Extract technical metadata & EXIF/GNSS coordinates (or UNAVAILABLE_NO_GNSS).
    3. Run real Gemini multimodal structured disaster assessment (AI_IMAGE_INTERPRETATION).
    """
    global LATEST_ANALYSIS_SUMMARY

    content, stored_name, safe_name, metadata = await _validate_and_store_image(file)

    try:
        gemini_result = await run_in_threadpool(
            analyze_disaster_image, content, file.content_type or "image/jpeg"
        )
    except GeminiConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        err_text = str(exc)
        status_code = 502
        if "401" in err_text or "API_KEY_INVALID" in err_text or "PERMISSION_DENIED" in err_text:
            status_code = 401
            detail = "Gemini API rejected the configured GEMINI_API_KEY. Please verify the key in backend/.env."
        elif "429" in err_text or "RESOURCE_EXHAUSTED" in err_text:
            status_code = 429
            detail = "Gemini API quota or rate limit exceeded. Please try again shortly."
        else:
            detail = f"Gemini API analysis failed: {err_text}"
        raise HTTPException(status_code=status_code, detail=detail) from exc

    analyzed_at = datetime.now(timezone.utc).isoformat()
    LATEST_ANALYSIS_SUMMARY = {
        "upload_id": stored_name,
        "filename": safe_name,
        "primary_hazard_category": gemini_result["assessment"]["primary_hazard_category"],
        "severity_level": gemini_result["assessment"]["severity_level"],
        "confidence_level": gemini_result["assessment"]["confidence_level"],
        "location_status": metadata["location_status"],
        "assessment_classification": gemini_result["assessment_classification"],
        "model_used": gemini_result["model_used"],
        "analyzed_at_utc": analyzed_at,
    }

    return {
        "upload_id": stored_name,
        "analysis_status": "COMPLETED",
        "assessment_classification": gemini_result["assessment_classification"],
        "validation_disclaimer": gemini_result["validation_disclaimer"],
        "model_used": gemini_result["model_used"],
        "metadata": metadata,
        "assessment": gemini_result["assessment"],
        "analyzed_at_utc": analyzed_at,
    }


@app.post("/api/imagery/detect")
async def detect_imagery(file: UploadFile = File(...)):
    """
    Stage 3 Pretrained YOLO Object Detection & Video Frame Processing.
    """
    global LATEST_DETECTION_SUMMARY

    safe_name = Path(file.filename or "media.bin").name
    kind = _classify_upload_kind(safe_name, file.content_type)
    content = await file.read()
    size_bytes = len(content)

    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    max_bytes = MAX_IMAGE_BYTES if kind == "image" else MAX_VIDEO_BYTES
    if size_bytes > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded {kind} exceeds the {limit_mb} MB size limit.",
        )

    stored_name = f"{uuid4().hex[:10]}_{safe_name}"
    target_path = UPLOAD_DIR / stored_name
    target_path.write_bytes(content)

    detected_at = datetime.now(timezone.utc).isoformat()
    metadata: dict[str, Any] | None = None

    try:
        if kind == "image":
            try:
                metadata = extract_image_metadata(
                    content, safe_name, file.content_type or "image/jpeg"
                )
            except Exception as exc:
                raise HTTPException(
                    status_code=400,
                    detail=f"Image could not be decoded: {exc}",
                ) from exc

            detection_result = await run_in_threadpool(
                detect_image, target_path, safe_name, detected_at
            )
        else:
            metadata = {
                "filename": safe_name,
                "mime_type": file.content_type or "video/mp4",
                "size_bytes": size_bytes,
                "size_kb": round(size_bytes / 1024, 2),
                "location_status": "UNAVAILABLE_NO_GNSS",
                "coordinates": None,
            }
            detection_result = await run_in_threadpool(
                detect_video, target_path, safe_name
            )
            if "video_metadata" in detection_result:
                metadata["video_metadata"] = detection_result["video_metadata"]
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"YOLO object detection failed: {exc}",
        ) from exc

    DETECTION_RECORDS.extend(detection_result["detections"])
    if len(DETECTION_RECORDS) > 500:
        del DETECTION_RECORDS[: len(DETECTION_RECORDS) - 500]

    LATEST_DETECTION_SUMMARY = {
        "upload_id": stored_name,
        "filename": safe_name,
        "source_type": detection_result["source_type"],
        "model_name": detection_result["model_name"],
        "weights_file": detection_result["weights_file"],
        "device": detection_result["device"],
        "inference_time_ms": detection_result["inference_time_ms"],
        "frames_processed": detection_result["frames_processed"],
        "total_detections": detection_result["total_detections"],
        "detected_at_utc": detected_at,
    }

    return {
        "upload_id": stored_name,
        "detection_status": "COMPLETED",
        "metadata": metadata,
        "detected_at_utc": detected_at,
        **detection_result,
    }


@app.post("/api/pipeline/run")
async def run_pipeline_endpoint(
    file: UploadFile | None = File(None),
    zone: str | None = Form(None),
    existing_upload_id: str | None = Form(None),
    existing_detection_json: str | None = Form(None),
    existing_analysis_json: str | None = Form(None),
):
    """
    Stage 4 Five-Agent Disaster Intelligence Orchestration:
    Runs Agents 1 -> 5 sequentially on an uploaded image/video (or an existing
    upload_id / pre-computed Stage 2-3 payloads) and stores the resulting incident.
    """
    global LATEST_PIPELINE_SUMMARY, LATEST_DETECTION_SUMMARY, LATEST_ANALYSIS_SUMMARY

    if file is not None:
        safe_name = Path(file.filename or "media.bin").name
        kind = _classify_upload_kind(safe_name, file.content_type)
        content = await file.read()
        size_bytes = len(content)
        if size_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        max_bytes = MAX_IMAGE_BYTES if kind == "image" else MAX_VIDEO_BYTES
        if size_bytes > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded {kind} exceeds the {limit_mb} MB size limit.",
            )

        stored_name = f"{uuid4().hex[:10]}_{safe_name}"
        target_path = UPLOAD_DIR / stored_name
        target_path.write_bytes(content)
        mime_type = file.content_type or ("image/jpeg" if kind == "image" else "video/mp4")
    elif existing_upload_id:
        safe_stored = Path(existing_upload_id).name
        target_path = UPLOAD_DIR / safe_stored
        if not target_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Previously uploaded file '{safe_stored}' was not found.",
            )
        safe_name = safe_stored.split("_", 1)[1] if "_" in safe_stored else safe_stored
        kind = _classify_upload_kind(safe_name, None)
        content = target_path.read_bytes()
        mime_type = "image/jpeg" if kind == "image" else "video/mp4"
    else:
        raise HTTPException(
            status_code=400,
            detail="Please upload an image or video file to run the 5-agent pipeline.",
        )

    parsed_det = None
    parsed_gemini = None
    if existing_detection_json:
        try:
            parsed_det = json.loads(existing_detection_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid existing_detection_json: {exc}") from exc
    if existing_analysis_json:
        try:
            parsed_gemini = json.loads(existing_analysis_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid existing_analysis_json: {exc}") from exc

    try:
        pipeline_result = await asyncio.to_thread(
            run_five_agent_pipeline,
            file_path=target_path,
            file_bytes=content,
            filename=safe_name,
            source_type=kind,
            mime_type=mime_type,
            zone=zone,
            existing_detection=parsed_det,
            existing_gemini=parsed_gemini,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"5-agent pipeline orchestration failed: {exc}",
        ) from exc

    if parsed_det is None and pipeline_result.detection_payload.get("detections"):
        DETECTION_RECORDS.extend(pipeline_result.detection_payload["detections"])
        if len(DETECTION_RECORDS) > 500:
            del DETECTION_RECORDS[: len(DETECTION_RECORDS) - 500]

    LATEST_PIPELINE_SUMMARY = {
        "run_id": pipeline_result.run_id,
        "incident_id": pipeline_result.incident_id,
        "source_file": pipeline_result.source_file,
        "zone_selected": pipeline_result.zone_selected,
        "priority_score": pipeline_result.priority_score,
        "triage_tier": pipeline_result.triage_tier,
        "severity": pipeline_result.severity,
        "total_execution_time_ms": pipeline_result.total_execution_time_ms,
        "created_at_utc": pipeline_result.created_at_utc,
    }

    return pipeline_result.model_dump()


# --- Single-Container Production SPA Static Serving ---
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """Serve built React assets or index.html fallback for non-API routes."""
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")

        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve()))
        ):
            return FileResponse(candidate)

        return FileResponse(FRONTEND_DIST_DIR / "index.html")
