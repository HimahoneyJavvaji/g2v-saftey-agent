"""Ollama transport that leaves scenario JSON parsing to the traceable generator."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Optional


class OllamaTransportError(RuntimeError):
    def __init__(self, message: str, raw_response: Optional[str] = None):
        RuntimeError.__init__(self, message)
        self.raw_response = raw_response


class OllamaRawClient:
    """Return Ollama's raw response text so parsing failures can be preserved."""

    def __init__(self, host: str, model: str, timeout_seconds: float = 120.0):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout_seconds = float(timeout_seconds)

    def generate_text(self, prompt: str, timeout_seconds: Optional[float] = None) -> str:
        timeout = self.timeout_seconds if timeout_seconds is None else float(timeout_seconds)
        if timeout <= 0.0:
            raise ValueError("Ollama request timeout must be positive")
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
        request = urllib.request.Request(
            self.host + "/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            try:
                body = error.read().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                body = None
            raise OllamaTransportError(
                "Ollama returned HTTP error {}".format(error.code),
                raw_response=body,
            ) from error
        except (TimeoutError, urllib.error.URLError, OSError) as error:
            raise OllamaTransportError(
                "Ollama request failed: {}".format(error)
            ) from error

        try:
            envelope = json.loads(body)
        except json.JSONDecodeError as error:
            raise OllamaTransportError(
                "Ollama returned an invalid response envelope",
                raw_response=body,
            ) from error
        if not isinstance(envelope, dict) or not isinstance(envelope.get("response"), str):
            raise OllamaTransportError(
                "Ollama response envelope has no string 'response' field",
                raw_response=body,
            )
        return envelope["response"]
