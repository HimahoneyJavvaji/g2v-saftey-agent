import json
import urllib.error
import urllib.request


class LLMUnavailableError(RuntimeError):
    """Raised when the configured LLM cannot be reached or used."""


class OllamaRequestTimeout(LLMUnavailableError):
    """Raised when one Ollama HTTP request reaches its configured timeout."""

    category = "llm_request_timeout"


class OllamaClient:
    def __init__(self, host, model, timeout_seconds=120):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout_seconds = float(timeout_seconds)
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def is_cancelled(self):
        return self.cancelled

    def generate_json(self, prompt, timeout_seconds=None):
        if self.cancelled:
            raise LLMUnavailableError("Ollama request was cancelled.")
        url = self.host + "/api/generate"
        request_timeout = (
            self.timeout_seconds
            if timeout_seconds is None
            else float(timeout_seconds)
        )
        if request_timeout <= 0:
            raise ValueError("Ollama request timeout must be positive")

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }

        data = json.dumps(payload).encode("utf-8")

        request = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=request_timeout,
            ) as response:
                raw = response.read().decode("utf-8")

        except TimeoutError as exc:
            raise OllamaRequestTimeout(
                "Ollama request timed out after {} seconds.".format(request_timeout)
            ) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise OllamaRequestTimeout(
                    "Ollama request timed out after {} seconds.".format(request_timeout)
                ) from exc
            raise LLMUnavailableError(
                "Could not connect to Ollama at {}".format(self.host)
            ) from exc
        except OSError as exc:
            raise LLMUnavailableError(
                "Could not connect to Ollama at {}".format(self.host)
            ) from exc

        try:
            response_data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise LLMUnavailableError(
                "Ollama returned invalid JSON."
            ) from exc

        if "response" not in response_data:
            raise LLMUnavailableError(
                "Ollama response did not contain a 'response' field."
            )

        try:
            return json.loads(response_data["response"])
        except (TypeError, json.JSONDecodeError) as exc:
            raise LLMUnavailableError(
                "Ollama returned a response that is not valid JSON."
            ) from exc