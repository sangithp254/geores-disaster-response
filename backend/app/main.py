"""
GeoRes Backend API
Product: GeoRes — Geospatial Intelligence & Disaster Response
Regional Context: India -> Tamil Nadu -> Chennai (expandable to other Indian states/cities)

Stage 3 adds pretrained YOLO object detection & OpenCV video frame sampling
(POST /api/imagery/detect) and serves annotated media via /api/media, while
preserving Stage 1 endpoints and Stage 2 Gemini AI_IMAGE_INTERPRETATION.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .gemini_analyzer import (
    MODEL_NAME,
    GeminiConfigError,
    analyze_disaster_image,
    is_gemini_configured,
)
from .image_metadata import extract_image_metadata
from .yolo_detector import MEDIA_DIR, detect_image, detect_video, get_yolo_status

BASE_DIR = Path(__file__).resolve().parent.parent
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

# In-memory Stage 2 & Stage 3 status caches (non-fabricated runtime records).
LATEST_ANALYSIS_SUMMARY: dict[str, Any] | None = None
LATEST_DETECTION_SUMMARY: dict[str, Any] | None = None
DETECTION_RECORDS: list[dict[str, Any]] = []

app = FastAPI(
    title="GeoRes API",
    description="Geospatial Intelligence & Disaster Response API (India / Tamil Nadu / Chennai)",
    version="0.3.0",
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
    """Health endpoint verifying the FastAPI service, Gemini, and YOLO readiness."""
    return {
        "status": "ok",
        "service": "GeoRes Backend API",
        "version": "0.3.0",
        "gemini_configured": is_gemini_configured(),
        "gemini_model": MODEL_NAME,
        "yolo": get_yolo_status(),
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
    All sample metrics and scenarios are explicitly marked as DEMONSTRATION data.
    AI status reflects both Gemini visual interpretation and YOLO detection pipelines.
    """
    gemini_ready = is_gemini_configured()
    yolo_info = get_yolo_status()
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
            "demonstration_data": "Sample metrics and scenarios shown below are DEMONSTRATION data for initial UI setup.",
            "live_data": "No live official alerts or emergency facility feeds are connected yet.",
            "historical_data": "Historical IMD/NRSC flood archive dataset is not yet loaded.",
        },
        "statistics": {
            "data_classification": "DEMONSTRATION",
            "items": [
                {
                    "id": "demo-scenarios",
                    "label": "Active Demo Scenarios",
                    "value": "4",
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
                    "id": "peak-inundation",
                    "label": "Sample Surge / Depth",
                    "value": "1.40 m",
                    "detail": "Simulated Coastal Scenario",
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
        "incidents": DEMONSTRATION_INCIDENTS,
        "agency_integrations": INDIAN_AGENCY_INTEGRATIONS,
        "ai_analysis_status": {
            "engine_state": (
                f"Ready ({MODEL_NAME} + {yolo_info['weights_file']})"
                if gemini_ready
                else f"YOLO Ready / Gemini Key Missing ({yolo_info['weights_file']})"
            ),
            "pipeline_ready": gemini_ready,
            "model": MODEL_NAME,
            "classification": "AI_IMAGE_INTERPRETATION",
            "yolo_status": yolo_info,
            "imagery_queue_count": len(list(UPLOAD_DIR.glob("*"))),
            "total_detection_records": len(DETECTION_RECORDS),
            "latest_analysis": LATEST_ANALYSIS_SUMMARY,
            "latest_detection": LATEST_DETECTION_SUMMARY,
            "note": (
                "Stage 3 active: YOLO runs local pretrained object detection (images & videos) "
                "strictly separated from Gemini's AI_IMAGE_INTERPRETATION summary."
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
            "Image stored and metadata extracted. Call /api/imagery/analyze or "
            "/api/imagery/detect to run analysis."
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
    Stage 3 Pretrained YOLO Object Detection & Video Frame Processing:
    - Accepts images (JPEG, PNG, WebP, TIFF) and short UAV/drone videos (MP4, AVI, MOV).
    - Samples videos at 1 frame/sec (capped at 12 frames) using OpenCV.
    - Returns structured detection records, device, inference time (ms), and annotated media URL.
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
