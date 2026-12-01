"""
Pretrained YOLO object detection & OpenCV video frame sampling for GeoRes.
Uses ultralytics (yolo26n.pt with fallback to yolo11n.pt) on CPU or CUDA.
Keeps object detection records strictly factual and separate from Gemini's
AI_IMAGE_INTERPRETATION summary.
"""

from pathlib import Path
from threading import Lock
import time
from typing import Any
from uuid import uuid4

import cv2
import torch
from ultralytics import YOLO

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
MEDIA_DIR = BASE_DIR / "media"
MODELS_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

MODEL_CANDIDATES = [
    ("YOLO26n", "yolo26n.pt"),
    ("YOLO11n", "yolo11n.pt"),
]

# Classes particularly relevant for disaster assessment & emergency response.
DISASTER_RELEVANT_CLASSES = {
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "bus",
    "train",
    "truck",
    "boat",
    "airplane",
}

MAX_VIDEO_SAMPLED_FRAMES = 12
CONFIDENCE_THRESHOLD = 0.25

_model_lock = Lock()
_loaded_model: YOLO | None = None
_loaded_model_info: dict[str, str] | None = None


def get_yolo_model() -> tuple[YOLO, dict[str, str]]:
    """
    Lazily load and cache the lightweight pretrained YOLO model.
    Tries yolo26n.pt first and falls back to yolo11n.pt if needed.
    """
    global _loaded_model, _loaded_model_info

    with _model_lock:
        if _loaded_model is not None and _loaded_model_info is not None:
            return _loaded_model, _loaded_model_info

        device = "cuda" if torch.cuda.is_available() else "cpu"
        last_error: Exception | None = None

        for model_name, weights_file in MODEL_CANDIDATES:
            weights_path = MODELS_DIR / weights_file
            try:
                model = YOLO(str(weights_path))
                _loaded_model = model
                _loaded_model_info = {
                    "model_name": model_name,
                    "weights_file": weights_file,
                    "device": device,
                }
                return _loaded_model, _loaded_model_info
            except Exception as exc:
                last_error = exc
                continue

        raise RuntimeError(
            f"Could not load pretrained YOLO weights ({MODEL_CANDIDATES}): {last_error}"
        )


def get_yolo_status() -> dict[str, Any]:
    """Return current YOLO configuration/availability without forcing model download."""
    cached_weights = next(
        (w for _, w in MODEL_CANDIDATES if (MODELS_DIR / w).exists()),
        MODEL_CANDIDATES[0][1],
    )
    return {
        "loaded": _loaded_model is not None,
        "model_name": _loaded_model_info["model_name"]
        if _loaded_model_info
        else "YOLO26n (auto-download on first run)",
        "weights_file": _loaded_model_info["weights_file"]
        if _loaded_model_info
        else cached_weights,
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "max_video_frames": MAX_VIDEO_SAMPLED_FRAMES,
    }


def _extract_frame_records(
    result: Any,
    source_file: str,
    source_type: str,
    frame_index: int,
    timestamp_label: str,
    model_version: str,
) -> list[dict[str, Any]]:
    """Convert Ultralytics Boxes output into structured GeoRes detection records."""
    records: list[dict[str, Any]] = []
    boxes = getattr(result, "boxes", None)
    if boxes is None or len(boxes) == 0:
        return records

    names = result.names or {}
    for box in boxes:
        cls_id = int(box.cls[0].item())
        object_class = str(names.get(cls_id, f"class_{cls_id}"))
        confidence = round(float(box.conf[0].item()), 4)
        x1, y1, x2, y2 = [round(float(v), 1) for v in box.xyxy[0].tolist()]

        records.append(
            {
                "record_id": f"DET-{uuid4().hex[:8].upper()}",
                "source_file": source_file,
                "source_type": source_type,
                "frame_index": frame_index,
                "timestamp": timestamp_label,
                "object_class": object_class,
                "is_disaster_relevant": object_class.lower() in DISASTER_RELEVANT_CLASSES,
                "bbox": [x1, y1, x2, y2],
                "confidence": confidence,
                "model_version": model_version,
            }
        )
    return records


def _summarize_classes(detections: list[dict[str, Any]]) -> dict[str, int]:
    """Count detections per class name."""
    counts: dict[str, int] = {}
    for item in detections:
        cls_name = item["object_class"]
        counts[cls_name] = counts.get(cls_name, 0) + 1
    return counts


def detect_image(image_path: Path, source_filename: str, timestamp_utc: str) -> dict[str, Any]:
    """Run pretrained YOLO detection on a single image and save an annotated output."""
    model, model_info = get_yolo_model()

    frame = cv2.imread(str(image_path))
    if frame is None:
        raise ValueError("OpenCV could not decode the uploaded image file.")

    t0 = time.perf_counter()
    results = model.predict(
        source=frame,
        conf=CONFIDENCE_THRESHOLD,
        device=model_info["device"],
        verbose=False,
    )
    inference_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    result = results[0]
    detections = _extract_frame_records(
        result=result,
        source_file=source_filename,
        source_type="image",
        frame_index=0,
        timestamp_label=timestamp_utc,
        model_version=model_info["weights_file"],
    )

    annotated_bgr = result.plot()
    annotated_filename = f"annotated_{uuid4().hex[:10]}.jpg"
    cv2.imwrite(str(MEDIA_DIR / annotated_filename), annotated_bgr)

    return {
        "detection_classification": "YOLO_OBJECT_DETECTION",
        "source_type": "image",
        "source_file": source_filename,
        "model_name": model_info["model_name"],
        "weights_file": model_info["weights_file"],
        "device": model_info["device"],
        "inference_time_ms": inference_ms,
        "frames_processed": 1,
        "total_detections": len(detections),
        "class_counts": _summarize_classes(detections),
        "annotated_media_url": f"/api/media/{annotated_filename}",
        "annotated_media_type": "image",
        "annotated_frames": [
            {
                "frame_index": 0,
                "timestamp": "0.00s",
                "image_url": f"/api/media/{annotated_filename}",
                "detection_count": len(detections),
            }
        ],
        "detections": detections,
    }


def detect_video(video_path: Path, source_filename: str) -> dict[str, Any]:
    """
    Sample key frames from a short video at ~1 frame per second (capped at 12 frames),
    run pretrained YOLO on each sampled frame, and save annotated frames + video.
    """
    model, model_info = get_yolo_model()

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError("OpenCV could not open the uploaded video file.")

    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0.0 or fps > 240.0:
            fps = 25.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        sample_step = max(1, int(round(fps)))

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        run_token = uuid4().hex[:10]
        video_out_name = f"annotated_{run_token}.mp4"
        video_out_path = MEDIA_DIR / video_out_name
        writer = None
        if width > 0 and height > 0:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(video_out_path), fourcc, 1.0, (width, height))

        all_detections: list[dict[str, Any]] = []
        annotated_frames: list[dict[str, Any]] = []
        total_inference_ms = 0.0
        frame_idx = 0
        sampled_count = 0

        while sampled_count < MAX_VIDEO_SAMPLED_FRAMES:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % sample_step == 0:
                offset_sec = round(frame_idx / fps, 2)
                ts_label = f"{offset_sec:.2f}s"

                t0 = time.perf_counter()
                results = model.predict(
                    source=frame,
                    conf=CONFIDENCE_THRESHOLD,
                    device=model_info["device"],
                    verbose=False,
                )
                total_inference_ms += (time.perf_counter() - t0) * 1000.0

                result = results[0]
                frame_records = _extract_frame_records(
                    result=result,
                    source_file=source_filename,
                    source_type="video",
                    frame_index=frame_idx,
                    timestamp_label=ts_label,
                    model_version=model_info["weights_file"],
                )
                all_detections.extend(frame_records)

                annotated_bgr = result.plot()
                frame_img_name = f"annotated_{run_token}_f{frame_idx}.jpg"
                cv2.imwrite(str(MEDIA_DIR / frame_img_name), annotated_bgr)
                if writer is not None and writer.isOpened():
                    writer.write(annotated_bgr)

                annotated_frames.append(
                    {
                        "frame_index": frame_idx,
                        "timestamp": ts_label,
                        "image_url": f"/api/media/{frame_img_name}",
                        "detection_count": len(frame_records),
                    }
                )
                sampled_count += 1

            frame_idx += 1

        if writer is not None:
            writer.release()
    finally:
        cap.release()

    if not annotated_frames:
        raise ValueError("No readable video frames were found in the uploaded file.")

    # Pick the frame with the highest number of detections as primary preview image,
    # while also providing all sampled frames and the annotated MP4 download link.
    best_frame = max(annotated_frames, key=lambda f: f["detection_count"])
    annotated_video_url = (
        f"/api/media/{video_out_name}" if video_out_path.exists() else None
    )

    return {
        "detection_classification": "YOLO_OBJECT_DETECTION",
        "source_type": "video",
        "source_file": source_filename,
        "model_name": model_info["model_name"],
        "weights_file": model_info["weights_file"],
        "device": model_info["device"],
        "inference_time_ms": round(total_inference_ms, 2),
        "video_metadata": {
            "fps": round(fps, 2),
            "total_frames": total_frames,
            "sample_rate": "1 frame/sec",
            "max_frames_cap": MAX_VIDEO_SAMPLED_FRAMES,
            "frames_sampled": len(annotated_frames),
            "resolution_px": f"{width} x {height} px" if width and height else "Unknown",
        },
        "frames_processed": len(annotated_frames),
        "total_detections": len(all_detections),
        "class_counts": _summarize_classes(all_detections),
        "annotated_media_url": best_frame["image_url"],
        "annotated_media_type": "video_frames",
        "annotated_video_url": annotated_video_url,
        "annotated_frames": annotated_frames,
        "detections": all_detections,
    }
