"""
Image metadata and EXIF/GNSS extraction utilities for GeoRes.
Explicitly reports UNAVAILABLE_NO_GNSS when no GPS coordinates exist in EXIF,
never inventing location coordinates.
"""

from io import BytesIO
from typing import Any

from PIL import ExifTags, Image

GPS_IFD_TAG = 0x8825


def _rational_to_float(value: Any) -> float:
    """Convert a Pillow EXIF rational or numeric value into a float."""
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        numerator, denominator = value
        return float(numerator) / float(denominator)


def _dms_to_decimal(dms: tuple[Any, Any, Any], ref: str) -> float:
    """Convert degrees/minutes/seconds EXIF tuple and hemisphere ref to decimal degrees."""
    degrees = _rational_to_float(dms[0])
    minutes = _rational_to_float(dms[1])
    seconds = _rational_to_float(dms[2])
    decimal = degrees + (minutes / 60.0) + (seconds / 3600.0)
    if ref in ("S", "W"):
        decimal = -decimal
    return round(decimal, 6)


def _extract_gps_coordinates(exif: Image.Exif) -> dict[str, Any] | None:
    """Extract WGS84 lat/lon/altitude from EXIF GPSInfo if present and valid."""
    try:
        gps_ifd = exif.get_ifd(GPS_IFD_TAG)
    except Exception:
        return None

    if not gps_ifd:
        return None

    gps_named = {ExifTags.GPSTAGS.get(tag, tag): val for tag, val in gps_ifd.items()}
    lat_vals = gps_named.get("GPSLatitude")
    lat_ref = gps_named.get("GPSLatitudeRef")
    lon_vals = gps_named.get("GPSLongitude")
    lon_ref = gps_named.get("GPSLongitudeRef")

    if not (lat_vals and lat_ref and lon_vals and lon_ref):
        return None

    if isinstance(lat_ref, bytes):
        lat_ref = lat_ref.decode(errors="ignore")
    if isinstance(lon_ref, bytes):
        lon_ref = lon_ref.decode(errors="ignore")

    try:
        lat = _dms_to_decimal(lat_vals, str(lat_ref).strip().upper())
        lon = _dms_to_decimal(lon_vals, str(lon_ref).strip().upper())
    except Exception:
        return None

    coords: dict[str, Any] = {
        "lat": lat,
        "lon": lon,
        "coordinate_system": "WGS84",
    }

    alt_val = gps_named.get("GPSAltitude")
    if alt_val is not None:
        try:
            altitude = round(_rational_to_float(alt_val), 2)
            if gps_named.get("GPSAltitudeRef") == 1:
                altitude = -altitude
            coords["altitude_m"] = altitude
        except Exception:
            pass

    return coords


def extract_image_metadata(
    content: bytes,
    filename: str,
    content_type: str,
) -> dict[str, Any]:
    """
    Extract basic technical metadata and EXIF/GNSS tags from uploaded image bytes.
    Returns location_status='UNAVAILABLE_NO_GNSS' when no GPS metadata is embedded.
    """
    metadata: dict[str, Any] = {
        "filename": filename,
        "mime_type": content_type,
        "size_bytes": len(content),
        "size_kb": round(len(content) / 1024, 2),
        "format": None,
        "resolution": None,
        "capture_timestamp": None,
        "camera_model": None,
        "location_status": "UNAVAILABLE_NO_GNSS",
        "coordinates": None,
    }

    with Image.open(BytesIO(content)) as img:
        metadata["format"] = img.format
        metadata["resolution"] = {
            "width_px": img.width,
            "height_px": img.height,
            "label": f"{img.width} x {img.height} px",
        }

        exif = img.getexif()
        if exif:
            named_exif = {ExifTags.TAGS.get(k, k): v for k, v in exif.items()}
            capture_ts = named_exif.get("DateTimeOriginal") or named_exif.get("DateTime")
            if capture_ts:
                metadata["capture_timestamp"] = str(capture_ts)

            make = str(named_exif.get("Make") or "").strip()
            model = str(named_exif.get("Model") or "").strip()
            camera = " ".join(part for part in (make, model) if part)
            if camera:
                metadata["camera_model"] = camera

            coords = _extract_gps_coordinates(exif)
            if coords is not None:
                metadata["location_status"] = "GNSS_EXTRACTED_FROM_EXIF"
                metadata["coordinates"] = coords

    return metadata
