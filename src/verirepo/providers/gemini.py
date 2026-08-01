"""Optional Gemini structured-output backend."""

from __future__ import annotations

import contextlib
import importlib
import os
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from verirepo.config import Settings
from verirepo.errors import ConfigurationError, ProviderError
from verirepo.providers.base import ProviderHealth

ModelT = TypeVar("ModelT", bound=BaseModel)
ClientFactory = Callable[[str, Settings], tuple[Any, Any]]


def _load_google_client(api_key: str, settings: Settings) -> tuple[Any, Any]:
    try:
        genai = importlib.import_module("google.genai")
        types = importlib.import_module("google.genai.types")
    except ImportError as exc:
        msg = "Gemini support is not installed. Install with: pip install 'verirepo[gemini]'"
        raise ConfigurationError(msg) from exc
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=settings.provider_timeout_ms),
    )
    return client, types


def _safe_provider_message(exc: BaseException, api_key: str) -> str:
    message = str(exc).replace(api_key, "<redacted>").replace("\n", " ").strip()
    return (message or type(exc).__name__)[:500]


def _response_text_or_error(response: Any) -> str:
    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        msg = "Gemini returned no structured response content."
        raise ProviderError(msg)
    return text


class GeminiBackend:
    """Optional hosted backend implementing the same structured boundary as Ollama."""

    def __init__(
        self,
        settings: Settings,
        *,
        client_factory: ClientFactory = _load_google_client,
    ) -> None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            msg = "GEMINI_API_KEY is required when provider=gemini."
            raise ConfigurationError(msg)
        self._settings = settings
        self._api_key = api_key
        self._client_factory = client_factory

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._settings.gemini_model

    def generate(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_model: type[ModelT],
    ) -> ModelT:
        client, types = self._client_factory(self._api_key, self._settings)
        try:
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0,
                    candidate_count=1,
                    max_output_tokens=self._settings.provider_max_output_tokens,
                    response_mime_type="application/json",
                    response_schema=response_model,
                ),
            )
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, response_model):
                return parsed
            if parsed is not None:
                return response_model.model_validate(parsed)
            text = _response_text_or_error(response)
            return response_model.model_validate_json(text)
        except ProviderError:
            raise
        except (ValidationError, ValueError, TypeError) as exc:
            msg = f"Gemini returned invalid structured output: {type(exc).__name__}"
            raise ProviderError(msg) from exc
        except Exception as exc:
            detail = _safe_provider_message(exc, self._api_key)
            msg = f"Gemini request failed: {detail}"
            raise ProviderError(msg) from exc
        finally:
            close = getattr(client, "close", None)
            if callable(close):
                with contextlib.suppress(Exception):
                    close()

    def health_check(self) -> ProviderHealth:
        # Instantiate the SDK client without making a billable generation request.
        client, _types = self._client_factory(self._api_key, self._settings)
        try:
            return ProviderHealth(
                provider=self.provider_name,
                model=self.model_name,
                ready=True,
                detail=(
                    "Gemini credentials and SDK are configured. Live model access is checked "
                    "on the first generation request."
                ),
            )
        finally:
            close = getattr(client, "close", None)
            if callable(close):
                with contextlib.suppress(Exception):
                    close()
