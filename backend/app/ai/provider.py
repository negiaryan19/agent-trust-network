"""Optional configurable LLM adapter (Ollama or OpenAI-compatible HTTP endpoint)."""

import json
import os

import httpx
from pydantic import ValidationError

from ..core.policy import AI_MAX_RETRIES, AI_TIMEOUT_SECONDS
from .schemas import LLMIntentOutput


def get_ai_status() -> dict:
    """Return the active execution mode honestly without mislabeling TF-IDF."""
    provider = os.getenv("RELAY_LLM_PROVIDER", "offline").strip().lower()
    model = os.getenv("RELAY_LLM_MODEL", "").strip()
    if provider == "ollama" and model:
        return {
            "mode": "ai_enhanced",
            "provider": "ollama",
            "model": model,
            "label": f"AI-Enhanced · Ollama ({model})",
            "note": (
                "Optional LLM extracts structured requests only. "
                "Identity, discovery, verification, and trust remain deterministic."
            ),
        }
    if provider == "openai_compatible" and model:
        base_url = os.getenv("RELAY_LLM_BASE_URL", "").strip()
        api_key = os.getenv("RELAY_LLM_API_KEY", "").strip()
        if base_url and api_key:
            return {
                "mode": "ai_enhanced",
                "provider": "openai_compatible",
                "model": model,
                "label": f"AI-Enhanced · {model}",
                "note": (
                    "Optional hosted/compatible LLM extracts structured requests only. "
                    "Identity, discovery, verification, and trust remain deterministic."
                ),
            }
    return {
        "mode": "offline",
        "provider": "offline",
        "model": None,
        "label": "Offline Mode · TF-IDF Lexical Retrieval",
        "note": (
            "Uses scikit-learn TF-IDF cosine similarity and deterministic rules "
            "(not generative AI). Zero API keys or external calls required."
        ),
    }


def call_llm(prompt: str, status: dict) -> LLMIntentOutput:
    """Call configured LLM with strict timeout, bounded retries, and envelope checks."""
    system = (
        "Extract workshop scheduling intent as strict JSON ONLY with keys: "
        "activity_text (string), seats (integer or null), "
        "allowed (subset of ['09:00','10:00','11:00'] or null), "
        "day (string), explanation (short string). "
        "Do not invent rooms, bookings, scores, or permissions. "
        "If a range is '9 AM to 11 AM', allowed start slots are ['09:00','10:00']."
    )
    last_error: Exception | None = None
    for _ in range(AI_MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=AI_TIMEOUT_SECONDS) as client:
                if status["provider"] == "ollama":
                    base = os.getenv("RELAY_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
                    resp = client.post(
                        f"{base}/api/chat",
                        json={
                            "model": status["model"],
                            "stream": False,
                            "format": "json",
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                    msg = payload.get("message") if isinstance(payload, dict) else None
                    raw_text = msg.get("content") if isinstance(msg, dict) else None
                    if not isinstance(raw_text, str):
                        raise ValueError("Malformed Ollama response envelope")
                else:
                    base = os.environ["RELAY_LLM_BASE_URL"].rstrip("/")
                    key = os.environ["RELAY_LLM_API_KEY"]
                    resp = client.post(
                        f"{base}/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={
                            "model": status["model"],
                            "temperature": 0,
                            "response_format": {"type": "json_object"},
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                    choices = payload.get("choices") if isinstance(payload, dict) else None
                    if (
                        not isinstance(choices, list)
                        or not choices
                        or not isinstance(choices[0], dict)
                    ):
                        raise ValueError("Malformed OpenAI-compatible response envelope")
                    msg = choices[0].get("message")
                    raw_text = msg.get("content") if isinstance(msg, dict) else None
                    if not isinstance(raw_text, str):
                        raise ValueError("Malformed OpenAI-compatible message envelope")
            return LLMIntentOutput.model_validate(json.loads(raw_text))
        except (
            httpx.HTTPError,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
            ValidationError,
        ) as exc:
            last_error = exc
    raise RuntimeError(f"LLM extraction failed after retries: {type(last_error).__name__}")
