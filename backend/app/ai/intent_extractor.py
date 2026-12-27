"""Unified dual-mode intent extractor with safe offline fallback."""

from .offline_engine import extract_day_offline, extract_seats_offline, extract_slots_offline
from .provider import call_llm, get_ai_status


def extract_request(
    natural_text: str,
    fallback_seats: int = 30,
    fallback_allowed: list[str] | None = None,
) -> dict:
    """Parse a natural-language workshop request into structured inputs."""
    cleaned = natural_text.strip()
    status = get_ai_status()
    warnings: list[str] = []
    default_slots = list(fallback_allowed) if fallback_allowed else ["09:00", "10:00"]

    if status["mode"] == "ai_enhanced":
        try:
            parsed = call_llm(cleaned, status)
            allowed = sorted(set(parsed.allowed)) if parsed.allowed else default_slots
            return {
                "text": parsed.activity_text[:140],
                "seats": parsed.seats if parsed.seats is not None else fallback_seats,
                "allowed": allowed,
                "day": parsed.day,
                "needs_clarification": False,
                "clarification_reason": None,
                "mode": "ai_enhanced",
                "provider": status["provider"],
                "model": status["model"],
                "explanation": parsed.explanation,
                "warnings": warnings,
            }
        except RuntimeError as exc:
            warnings.append(f"{exc}; fell back to offline rule extraction.")

    extracted_seats = extract_seats_offline(cleaned)
    extracted_slots, unsupported_time = extract_slots_offline(cleaned)
    clarification_reason = (
        "Requested time window is outside the available Monday slots (09:00, 10:00, 11:00)."
        if unsupported_time
        else None
    )
    return {
        "text": cleaned[:140],
        "seats": extracted_seats if extracted_seats is not None else fallback_seats,
        "allowed": extracted_slots if extracted_slots else ([] if unsupported_time else default_slots),
        "day": extract_day_offline(cleaned),
        "needs_clarification": unsupported_time,
        "clarification_reason": clarification_reason,
        "mode": "offline",
        "provider": "offline",
        "model": None,
        "explanation": (
            clarification_reason
            if clarification_reason
            else "Extracted with deterministic patterns; activity matching uses "
            "scikit-learn TF-IDF cosine similarity."
        ),
        "warnings": warnings,
    }
