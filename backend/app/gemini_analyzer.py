"""
Gemini API integration for GeoRes disaster image interpretation.
Reads GEMINI_API_KEY from backend/.env via python-dotenv and never exposes it.
Uses the current google-genai SDK (Interactions API) with gemini-4-hydrogen
and automatic fallback to gemini-3.5-flash-lite if the primary model returns
a transient 503/429 availability error.
"""

import base64
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

MODEL_NAME = "gemini-4-hydrogen"
FALLBACK_MODELS = [MODEL_NAME, "gemini-3.5-flash-lite"]
PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "YOUR_KEY_HERE"}

SYSTEM_PROMPT = (
    "You are GeoRes AI, a disaster assessment assistant focused on India, "
    "with Tamil Nadu and Chennai as the primary region. "
    "Analyze the uploaded image objectively for signs of urban flooding, "
    "waterlogging, cyclone or wind damage, heavy rainfall runoff, coastal surge, "
    "blocked roads, and visible structures, vehicles, or people. "
    "Always use metric units (metres, kilometres, Celsius) if estimating scale, "
    "never invent geographic coordinates, emergency facility names, or official "
    "government alerts, and clearly state visual limitations or uncertainty."
)


class ObservedElements(BaseModel):
    visible_structures: str = Field(
        description="Summary of buildings, bridges, poles, walls, or infrastructure visible and any apparent damage."
    )
    visible_vehicles: str = Field(
        description="Summary of vehicles visible (e.g., cars, two-wheelers, buses, boats) and whether stranded or submerged."
    )
    visible_people: str = Field(
        description="Whether people are visible and their apparent situation without identifying individuals."
    )
    water_or_drainage_indicators: str = Field(
        description="Visible waterlogging, floodwater depth cues, storm drains, canals, or coastal surge signs."
    )
    road_access_status: Literal[
        "Passable",
        "Partially Obstructed / Waterlogged",
        "Blocked / Impassable",
        "Not Applicable / Unclear",
    ] = Field(description="Apparent passability of visible roads or pathways.")


class DisasterImageAssessment(BaseModel):
    hazard_summary: str = Field(
        description="Concise 1-3 sentence plain-language summary of what the image shows."
    )
    primary_hazard_category: Literal[
        "Urban Flooding",
        "Cyclone / Wind Damage",
        "Heavy Rainfall / Waterlogging",
        "Coastal Surge",
        "Structural / Road Obstruction",
        "No Clear Disaster Hazard",
        "Uncertain / Unclear Imagery",
    ] = Field(description="Primary disaster or hazard category observed.")
    severity_level: Literal["Critical", "High", "Moderate", "Low", "None / Unclear"] = Field(
        description="Visual severity estimate based only on observable evidence."
    )
    observed_elements: ObservedElements
    chennai_tamil_nadu_relevance: str = Field(
        description="How the visual evidence relates to Chennai / Tamil Nadu response priorities (urban flooding, cyclones, heavy rainfall) without inventing unverified locations."
    )
    recommended_next_checks: list[str] = Field(
        description="2 to 4 practical verification or field-check actions for responders."
    )
    confidence_level: Literal["High", "Medium", "Low"] = Field(
        description="Confidence in visual interpretation given image clarity and framing."
    )
    uncertainty_notes: str = Field(
        description="Explicit notes on image limits, occlusions, unknown depth, or lack of ground truth."
    )
    explainable_reasoning: str = Field(
        description="Step-by-step explanation citing specific visual cues that led to this assessment."
    )


class GeminiConfigError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or still set to a placeholder."""


def get_gemini_api_key() -> str:
    """Load backend/.env and return the configured GEMINI_API_KEY if set."""
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    return os.getenv("GEMINI_API_KEY", "").strip()


def is_gemini_configured() -> bool:
    """Return True if a non-placeholder GEMINI_API_KEY is present."""
    return get_gemini_api_key() not in PLACEHOLDER_KEYS


def _is_transient_capacity_error(exc: Exception) -> bool:
    """Return True when Gemini responds with temporary 503/429 or timeout limits."""
    text = str(exc).lower()
    return any(
        token in text
        for token in (
            "503",
            "service_unavailable",
            "high demand",
            "429",
            "resource_exhausted",
            "timed out",
            "timeout",
        )
    )


def analyze_disaster_image(image_bytes: bytes, mime_type: str) -> dict:
    """
    Send an uploaded image to Gemini and return structured AI_IMAGE_INTERPRETATION
    JSON output, falling back to gemini-3.5-flash-lite if gemini-4-hydrogen has
    transient high-demand availability errors.
    """
    api_key = get_gemini_api_key()
    if api_key in PLACEHOLDER_KEYS:
        raise GeminiConfigError(
            "GEMINI_API_KEY is missing or not configured in backend/.env."
        )

    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=15000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )

    prompt = (
        "Analyze this image for GeoRes (India -> Tamil Nadu -> Chennai disaster assessment). "
        "Describe only what is visually observable in the image. Do not fabricate street names, "
        "coordinates, hospitals, shelters, or official agency alerts."
    )

    interaction = None
    selected_model = MODEL_NAME
    last_error: Exception | None = None

    for model_candidate in FALLBACK_MODELS:
        selected_model = model_candidate
        try:
            interaction = client.interactions.create(
                model=model_candidate,
                system_instruction=SYSTEM_PROMPT,
                input=[
                    {"type": "text", "text": prompt},
                    {"type": "image", "data": image_b64, "mime_type": mime_type},
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": DisasterImageAssessment.model_json_schema(),
                },
                store=False,
            )
            break
        except Exception as exc:
            last_error = exc
            if _is_transient_capacity_error(exc) and model_candidate != FALLBACK_MODELS[-1]:
                continue
            raise

    if interaction is None:
        raise last_error or RuntimeError("Gemini API request failed.")

    if not interaction.output_text:
        raise RuntimeError("Gemini API returned an empty response.")

    parsed = DisasterImageAssessment.model_validate_json(interaction.output_text)
    return {
        "assessment_classification": "AI_IMAGE_INTERPRETATION",
        "validation_disclaimer": (
            f"Structured AI visual interpretation via {selected_model} (not validated "
            "YOLO object detection or an official IMD/TNSDMA warning)."
        ),
        "model_used": selected_model,
        "assessment": parsed.model_dump(),
    }
