"""
Gemini AI service for GreenMind.

Uses the official `google-genai` Python SDK. The API key is read from the
GEMINI_API_KEY environment variable (never hard-code it).
"""

import logging
from functools import lru_cache

from django.conf import settings
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field

from . import prompts

logger = logging.getLogger(__name__)


class AIError(Exception):
    """A user-friendly error raised by the AI service."""


# ------------------------------------------------------------
# Response schemas (Gemini returns JSON matching these)
# ------------------------------------------------------------

class IdentifyResult(BaseModel):
    plant_name: str = Field(description="Common name of the visually identified plant. Empty string when unreliable.")
    scientific_name: str = Field(description="Scientific name only when sufficiently supported. Otherwise empty string.")
    confidence: float = Field(description="Visual identification confidence from 0 to 100.")
    description: str = Field(description="Concise description of visible plant characteristics.")
    care_tips: str = Field(description="Practical general care guidance appropriate for the identified plant.")
    is_healthy: bool = Field(description="True when no significant visible health problem is detected.")


class DiseaseResult(BaseModel):
    disease_name: str = Field(description="Most likely condition, or 'Healthy Plant'.")
    confidence: float = Field(description="Confidence from 0 to 100, following the confidence rules.")
    description: str
    symptoms: str = Field(description="Visible symptoms, one per line.")
    treatment: str = Field(description="Practical, safe treatment steps, one per line.")
    prevention: str = Field(description="Prevention advice, one per line.")
    is_healthy: bool


class CareTask(BaseModel):
    title: str
    description: str
    frequency: str = Field(description="For example: Every 3 days, Weekly, Monthly.")


class CareReportResult(BaseModel):
    plant_name: str
    scientific_name: str
    category: str = Field(description="For example: Houseplant, Succulent, Vegetable, Herb, Tree, Flowering plant.")
    identification_confidence: float = Field(description="Confidence from 0 to 100.")
    health_status: str = Field(description="One of: Healthy, Needs attention, Unhealthy.")
    health_score: int = Field(description="Visible health score from 0 to 100.")
    overview: str
    sunlight: str
    watering: str
    soil: str
    temperature: str
    humidity: str
    fertilizer: str
    symptoms: list[str] = Field(description="Visible symptoms. Empty list when healthy.")
    recommendations: list[str]
    care_schedule: list[CareTask]


# ------------------------------------------------------------
# Client
# ------------------------------------------------------------

@lru_cache(maxsize=1)
def _client() -> genai.Client:
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def _ensure_configured():
    if not settings.GEMINI_API_KEY:
        raise AIError(
            "GreenMind AI is not configured yet. The site owner needs to set the GEMINI_API_KEY environment variable."
        )


def _friendly_error(exc: Exception) -> AIError:
    logger.exception("Gemini request failed")
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        text = str(exc).lower()
        if code == 429 or "quota" in text or "resource_exhausted" in text:
            return AIError("AI usage limit reached. Please wait a minute and try again.")
        if code in (400, 401, 403) and ("api key" in text or "api_key" in text or "permission" in text):
            return AIError("GreenMind AI configuration error. Please check the Gemini API key.")
        if code == 404:
            return AIError("The configured Gemini model was not found. Please check GEMINI_MODEL.")
        if code and code >= 500:
            return AIError("GreenMind AI server is temporarily unavailable. Please try again later.")
    return AIError("Something went wrong while talking to GreenMind AI. Please try again.")


def _generate_structured(*, system: str, prompt: str, image: bytes, mime_type: str, schema: type[BaseModel]):
    _ensure_configured()
    try:
        response = _client().models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=[types.Part.from_bytes(data=image, mime_type=mime_type), prompt],
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0.2,
            ),
        )
    except Exception as exc:  # noqa: BLE001 - convert every SDK error to a friendly message
        raise _friendly_error(exc) from exc

    result = response.parsed
    if result is None:
        text = (response.text or "").strip()
        if not text:
            raise AIError("GreenMind AI returned an empty response. Please try another photo.")
        try:
            result = schema.model_validate_json(text)
        except ValueError as exc:
            logger.warning("Could not parse AI response: %s", text[:500])
            raise AIError("GreenMind AI returned an unexpected answer. Please try again.") from exc
    return result


# ------------------------------------------------------------
# Public API
# ------------------------------------------------------------

def identify_plant(image: bytes, mime_type: str) -> IdentifyResult:
    result = _generate_structured(
        system=prompts.IDENTIFY_SYSTEM,
        prompt=prompts.IDENTIFY_PROMPT,
        image=image,
        mime_type=mime_type,
        schema=IdentifyResult,
    )
    result.confidence = max(0.0, min(100.0, float(result.confidence)))
    return result


def detect_disease(image: bytes, mime_type: str) -> DiseaseResult:
    result = _generate_structured(
        system=prompts.DISEASE_SYSTEM,
        prompt=prompts.DISEASE_PROMPT,
        image=image,
        mime_type=mime_type,
        schema=DiseaseResult,
    )
    result.confidence = max(0.0, min(100.0, float(result.confidence)))
    return result


def generate_care_report(image: bytes, mime_type: str, hint: str = "") -> CareReportResult:
    prompt = prompts.REPORT_PROMPT
    if hint:
        prompt += f"\n\nThe owner says this plant might be: {hint[:120]}. Verify this using the image."
    result = _generate_structured(
        system=prompts.REPORT_SYSTEM,
        prompt=prompt,
        image=image,
        mime_type=mime_type,
        schema=CareReportResult,
    )
    result.identification_confidence = max(0.0, min(100.0, float(result.identification_confidence)))
    result.health_score = max(0, min(100, int(result.health_score)))
    return result


def chat_reply(history: list[tuple[str, str]], message: str) -> str:
    """
    history: list of (role, text) where role is "user" or "model", oldest first.
    """
    _ensure_configured()
    contents = [
        types.Content(role=role, parts=[types.Part.from_text(text=text)])
        for role, text in history
    ]
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))
    try:
        response = _client().models.generate_content(
            model=settings.GEMINI_CHAT_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=prompts.CHAT_SYSTEM, temperature=0.6),
        )
    except Exception as exc:  # noqa: BLE001
        raise _friendly_error(exc) from exc

    text = (response.text or "").strip()
    if not text:
        raise AIError("GreenMind AI returned an empty response. Please try again.")
    return text
