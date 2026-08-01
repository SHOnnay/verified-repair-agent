"""Local-first Ollama structured-output backend."""

from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, cast

from pydantic import BaseModel, ValidationError

from verirepo.errors import ConfigurationError, ProviderError
from verirepo.providers.base import ProviderHealth

if TYPE_CHECKING:
    from verirepo.config import Settings

ModelT = TypeVar("ModelT", bound=BaseModel)
JsonObject = dict[str, Any]
Requester = Callable[[str, str, JsonObject | None, float, int], JsonObject]


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects so a configured endpoint cannot silently change origin."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        _newurl: str,
    ) -> None:
        raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)


def _is_loopback_hostname(hostname: str) -> bool:
    normalized = hostname.rstrip(".").lower()
    if normalized == "localhost":
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def validate_ollama_base_url(raw: str, *, allow_remote: bool) -> str:
    """Validate and normalize an origin-only Ollama base URL."""

    value = raw.strip()
    if not value:
        msg = "VERIREPO_OLLAMA_BASE_URL must not be empty."
        raise ConfigurationError(msg)
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in {"http", "https"}:
        msg = "Ollama base URL must use http or https."
        raise ConfigurationError(msg)
    if not parsed.hostname:
        msg = "Ollama base URL must include a hostname."
        raise ConfigurationError(msg)
    if parsed.username is not None or parsed.password is not None:
        msg = "Ollama base URL must not contain credentials."
        raise ConfigurationError(msg)
    if parsed.query or parsed.fragment:
        msg = "Ollama base URL must not contain query or fragment data."
        raise ConfigurationError(msg)
    if parsed.path not in {"", "/"}:
        msg = "Ollama base URL must be an origin without a path."
        raise ConfigurationError(msg)
    try:
        _ = parsed.port
    except ValueError as exc:
        msg = "Ollama base URL contains an invalid port."
        raise ConfigurationError(msg) from exc
    if not allow_remote and not _is_loopback_hostname(parsed.hostname):
        msg = (
            "Remote Ollama endpoints are disabled by default. Set "
            "VERIREPO_ALLOW_REMOTE_OLLAMA=true only for an endpoint you trust."
        )
        raise ConfigurationError(msg)
    return value.rstrip("/")


def _decode_error_body(body: bytes) -> str:
    try:
        payload = json.loads(body.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, UnicodeError):
        return body.decode("utf-8", errors="replace").replace("\n", " ").strip()[:500]
    error_message = payload.get("error")
    if isinstance(error_message, str):
        return error_message.replace("\n", " ").strip()[:500]
    return ""


def _request_json(
    method: str,
    url: str,
    payload: JsonObject | None,
    timeout_seconds: float,
    max_response_bytes: int,
) -> JsonObject:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(  # noqa: S310 - base URL is validated before use.
        url,
        data=body,
        method=method,
        headers={"Accept": "application/json", "Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )
    try:
        with opener.open(request, timeout=timeout_seconds) as response:
            raw = response.read(max_response_bytes + 1)
    except urllib.error.HTTPError as exc:
        raw_error = exc.read(min(max_response_bytes, 16_384))
        detail = _decode_error_body(raw_error) or f"HTTP {exc.code}"
        msg = f"Ollama request failed: {detail}"
        raise ProviderError(msg) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        reason = getattr(exc, "reason", exc)
        detail = str(reason).replace("\n", " ").strip()[:500]
        raise ProviderError(
            "Could not reach Ollama. Start Ollama and verify VERIREPO_OLLAMA_BASE_URL"
            + (f": {detail}" if detail else ".")
        ) from exc
    if len(raw) > max_response_bytes:
        msg = "Ollama response exceeded the configured size limit."
        raise ProviderError(msg)
    try:
        decoded = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeError) as exc:
        msg = "Ollama returned malformed JSON."
        raise ProviderError(msg) from exc
    if not isinstance(decoded, dict):
        msg = "Ollama returned an unexpected non-object response."
        raise ProviderError(msg)
    return cast("JsonObject", decoded)


class OllamaBackend:
    """Schema-constrained backend using Ollama's local HTTP API."""

    def __init__(
        self,
        settings: Settings,
        *,
        requester: Requester = _request_json,
    ) -> None:
        self._settings = settings
        self._base_url = validate_ollama_base_url(
            settings.ollama_base_url,
            allow_remote=settings.allow_remote_ollama,
        )
        self._requester = requester

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._settings.ollama_model

    def generate(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_model: type[ModelT],
    ) -> ModelT:
        """Generate strict JSON and validate it with the requested Pydantic schema."""

        payload: JsonObject = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "think": False,
            "format": response_model.model_json_schema(),
            "options": {
                "temperature": 0,
                "num_predict": self._settings.provider_max_output_tokens,
            },
        }
        response = self._requester(
            "POST",
            f"{self._base_url}/api/chat",
            payload,
            self._settings.provider_timeout_ms / 1_000,
            self._settings.provider_max_response_bytes,
        )
        message = response.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            error = response.get("error")
            if isinstance(error, str) and error.strip():
                msg = f"Ollama generation failed: {error.strip()[:500]}"
                raise ProviderError(msg)
            msg = "Ollama returned no structured response content."
            raise ProviderError(msg)
        try:
            return response_model.model_validate_json(content)
        except (ValidationError, ValueError, TypeError) as exc:
            msg = f"Ollama returned invalid structured output: {type(exc).__name__}"
            raise ProviderError(msg) from exc

    def health_check(self) -> ProviderHealth:
        """Verify the local server and selected model without generating tokens."""

        version_response = self._requester(
            "GET",
            f"{self._base_url}/api/version",
            None,
            self._settings.provider_timeout_ms / 1_000,
            self._settings.provider_max_response_bytes,
        )
        model_response = self._requester(
            "POST",
            f"{self._base_url}/api/show",
            {"model": self.model_name, "verbose": False},
            self._settings.provider_timeout_ms / 1_000,
            self._settings.provider_max_response_bytes,
        )
        version = version_response.get("version")
        details = model_response.get("details")
        model_info = model_response.get("model_info")
        parameter_size = details.get("parameter_size") if isinstance(details, dict) else None
        quantization = details.get("quantization_level") if isinstance(details, dict) else None
        context_length: int | None = None
        if isinstance(model_info, dict):
            candidates = [
                value
                for key, value in model_info.items()
                if isinstance(key, str) and key.endswith(".context_length")
            ]
            if candidates and isinstance(candidates[0], int):
                context_length = candidates[0]
        return ProviderHealth(
            provider=self.provider_name,
            model=self.model_name,
            ready=True,
            detail="Ollama server is reachable and the configured model is installed.",
            endpoint=self._base_url,
            version=version if isinstance(version, str) else None,
            parameter_size=parameter_size if isinstance(parameter_size, str) else None,
            quantization=quantization if isinstance(quantization, str) else None,
            context_length=context_length,
        )
