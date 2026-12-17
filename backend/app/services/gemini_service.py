from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.schemas.mentor import MentorStructuredOutput

T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)


class GeminiServiceError(Exception):
    """Base exception for Gemini API failures."""


class GeminiConfigurationError(GeminiServiceError):
    """Raised when Gemini API key or model configuration is missing/invalid."""


class GeminiRateLimitError(GeminiServiceError):
    """Raised when Gemini API rate limit or quota is exceeded."""


class GeminiTimeoutError(GeminiServiceError):
    """Raised when a Gemini API call times out."""


@dataclass(frozen=True)
class GeminiResult:
    """Normalized result from a Gemini generation call."""

    structured: MentorStructuredOutput
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model_name: str


class GeminiService:
    """Centralized wrapper around the Google Gen AI Python SDK.

    All Gemini API calls in FORGE must go through this service so that
    authentication, model selection, error handling, structured parsing,
    and token tracking are handled consistently in one place.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._settings.is_gemini_configured:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not configured. Add it to your .env file and restart the backend."
            )
        if self._client is None:
            timeout_ms = max(1, self._settings.gemini_timeout_seconds) * 1000
            self._client = genai.Client(
                api_key=self._settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
        return self._client

    def _extract_usage(self, response: Any) -> tuple[int, int, int]:
        usage = getattr(response, "usage_metadata", None)
        if usage is None:
            return 0, 0, 0
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        total_tokens = int(getattr(usage, "total_token_count", 0) or (prompt_tokens + completion_tokens))
        return prompt_tokens, completion_tokens, total_tokens

    def _parse_structured_output(self, raw_text: str) -> MentorStructuredOutput:
        cleaned = (raw_text or "").strip()
        if not cleaned:
            raise GeminiServiceError("Gemini returned an empty response.")

        try:
            payload = json.loads(cleaned)
            return MentorStructuredOutput.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Malformed structured JSON from Gemini, falling back to plain text: %s", exc)
            return MentorStructuredOutput(
                reply=cleaned,
                teaching_level="LEVEL 1 — Investigation",
                hint_level=0,
                next_focus="Review the mentor's response and reply with your findings.",
            )

    def _handle_api_error(self, exc: Exception) -> GeminiServiceError:
        if isinstance(exc, GeminiServiceError):
            return exc
        if isinstance(exc, TimeoutError):
            return GeminiTimeoutError("Gemini API request timed out. Please try again.")

        if isinstance(exc, genai_errors.APIError):
            code = getattr(exc, "code", None)
            message = str(exc)
            lower_msg = message.lower()
            if code == 429 or "rate" in lower_msg or "quota" in lower_msg or "resource_exhausted" in lower_msg:
                return GeminiRateLimitError("Gemini API rate limit or quota exceeded. Please wait and retry.")
            if code in (401, 403) or "api key" in lower_msg or "permission" in lower_msg:
                return GeminiConfigurationError("Gemini API authentication failed. Check GEMINI_API_KEY in .env.")
            if code in (408, 504) or "timeout" in lower_msg or "deadline" in lower_msg:
                return GeminiTimeoutError("Gemini API request timed out. Please try again.")
            return GeminiServiceError(f"Gemini API error ({code}): {message}")

        return GeminiServiceError(f"Unexpected Gemini error: {exc}")

    def generate_mentor_response(
        self,
        system_prompt: str,
        conversation_contents: list[dict[str, Any]],
    ) -> GeminiResult:
        """Send a compact conversation payload to Gemini and return a structured response."""
        client = self._get_client()
        model_name = self._settings.gemini_model

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=conversation_contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=MentorStructuredOutput,
                    temperature=0.4,
                ),
            )
        except Exception as exc:
            raise self._handle_api_error(exc) from exc

        raw_text = getattr(response, "text", None) or ""
        structured = self._parse_structured_output(raw_text)
        prompt_tokens, completion_tokens, total_tokens = self._extract_usage(response)

        return GeminiResult(
            structured=structured,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            model_name=model_name,
        )

    def generate_structured_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float = 0.3,
    ) -> tuple[T, int, int, int, str]:
        """Generate structured JSON validated against an arbitrary Pydantic schema."""
        client = self._get_client()
        model_name = self._settings.gemini_model
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=schema_cls,
                    temperature=temperature,
                ),
            )
        except Exception as exc:
            raise self._handle_api_error(exc) from exc

        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise GeminiServiceError("Gemini returned an empty response.")
        try:
            parsed = schema_cls.model_validate(json.loads(raw_text))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise GeminiServiceError(f"Malformed JSON from Gemini for {schema_cls.__name__}: {exc}") from exc

        prompt_tokens, completion_tokens, total_tokens = self._extract_usage(response)
        return parsed, prompt_tokens, completion_tokens, total_tokens, model_name

    def test_connection(self) -> tuple[bool, str, int]:
        """Run a minimal prompt to verify Gemini API connectivity and model availability."""
        client = self._get_client()
        model_name = self._settings.gemini_model
        try:
            response = client.models.generate_content(
                model=model_name,
                contents="Reply with OK.",
                config=types.GenerateContentConfig(max_output_tokens=16, temperature=0.0),
            )
            _, _, total_tokens = self._extract_usage(response)
            return True, f"Connected to {model_name}.", total_tokens
        except Exception as exc:
            mapped = self._handle_api_error(exc)
            raise mapped from exc
