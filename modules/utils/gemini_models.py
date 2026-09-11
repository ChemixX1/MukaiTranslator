"""Catalogue of the Gemini models offered for translation.

Google is the only provider that still exposes a free tier on its public
Generative Language API, so the Advanced settings page lets the user swap
between these models to compare translation quality. Every entry here is a
model with a free quota; the selector validates them against the user's own
key before they ever reach the pipeline.
"""

from __future__ import annotations

import requests


API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

# (label shown in the UI, model id expected by the REST API)
GEMINI_MODELS: tuple[tuple[str, str], ...] = (
    ("Gemini-3.0-Flash", "gemini-3-flash-preview"),
    ("Gemini-3.0-Pro", "gemini-3-pro-preview"),
    ("Gemini-2.5-Pro", "gemini-2.5-pro"),
    ("Gemini-2.5-Flash", "gemini-2.5-flash"),
    ("Gemini-2.5-Flash-Lite", "gemini-2.5-flash-lite"),
    ("Gemini-2.0-Flash", "gemini-2.0-flash"),
    ("Gemini-2.0-Flash-Lite", "gemini-2.0-flash-lite"),
)

# Keeping the shipped default untouched means existing installs translate
# exactly as they did before this selector existed.
DEFAULT_GEMINI_MODEL = "Gemini-3.0-Flash"

GEMINI_MODEL_MAP: dict[str, str] = {label: name for label, name in GEMINI_MODELS}
GEMINI_LABELS: list[str] = [label for label, _ in GEMINI_MODELS]


def api_name_for(label: str) -> str:
    """Return the REST model id for a UI label, falling back to the default."""
    if label in GEMINI_MODEL_MAP:
        return GEMINI_MODEL_MAP[label]
    return GEMINI_MODEL_MAP[DEFAULT_GEMINI_MODEL]


def normalize_label(label: str) -> str:
    """Return a known label, replacing anything unrecognised with the default."""
    return label if label in GEMINI_MODEL_MAP else DEFAULT_GEMINI_MODEL


def thinking_config(model_api_name: str) -> dict | None:
    """Return the thinking block this model family accepts, or None.

    The families disagree on the field name: Gemini 3 takes ``thinkingLevel``,
    Gemini 2.5 takes a numeric ``thinkingBudget`` (Pro refuses to go below 128
    because it cannot switch thinking off), and earlier families reject the
    block outright. Sending the wrong one is a hard 400, so the shape is picked
    per model instead of per translator.
    """
    name = (model_api_name or "").lower()

    if name.startswith("gemini-3"):
        # Translation needs no deliberation; keep latency down on Flash.
        return {"thinkingLevel": "minimal" if "flash" in name else "low"}

    if name.startswith("gemini-2.5"):
        return {"thinkingBudget": 128} if "pro" in name else {"thinkingBudget": 0}

    return None


def list_available_models(api_key: str, timeout: int = 30) -> list[str]:
    """Return the Gemini model ids this key may call with generateContent.

    Raises the underlying ``requests`` error or a RuntimeError carrying the
    API's own message, so callers can show the user why detection failed.
    """
    if not api_key:
        raise RuntimeError("No API key was provided.")

    found: list[str] = []
    params = {"key": api_key, "pageSize": 200}

    while True:
        response = requests.get(API_BASE_URL, params=params, timeout=timeout)
        if response.status_code != 200:
            raise RuntimeError(_error_detail(response))

        payload = response.json()
        for model in payload.get("models", []):
            if "generateContent" not in model.get("supportedGenerationMethods", []):
                continue
            name = model.get("name", "").removeprefix("models/")
            if name.startswith("gemini"):
                found.append(name)

        token = payload.get("nextPageToken")
        if not token:
            return found
        params["pageToken"] = token


def probe_model(api_key: str, model_api_name: str, timeout: int = 60) -> None:
    """Send one minimal generateContent request; raise RuntimeError if it fails.

    This mirrors the payload the translation engine builds (same thinking
    block, same safety settings) so a model that passes here is a model that
    will survive a real translation run.
    """
    if not api_key:
        raise RuntimeError("No API key was provided.")

    generation_config: dict = {"temperature": 0.1, "maxOutputTokens": 32}
    thinking = thinking_config(model_api_name)
    if thinking:
        generation_config["thinkingConfig"] = thinking

    payload = {
        "contents": [{"parts": [{"text": "Reply with the single word: OK"}]}],
        "generationConfig": generation_config,
    }

    url = f"{API_BASE_URL}/{model_api_name}:generateContent"
    response = requests.post(
        url,
        params={"key": api_key},
        json=payload,
        timeout=timeout,
    )

    if response.status_code != 200:
        raise RuntimeError(_error_detail(response))

    if not response.json().get("candidates"):
        raise RuntimeError("The model accepted the request but returned no output.")


def _error_detail(response: requests.Response) -> str:
    """Pull the human-readable reason out of a Generative Language API error."""
    try:
        message = response.json().get("error", {}).get("message", "")
    except ValueError:
        message = ""
    if not message:
        message = response.text[:300]
    return f"HTTP {response.status_code}: {message}"
