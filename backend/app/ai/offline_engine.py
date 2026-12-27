"""Deterministic offline parser for student counts, days, and Monday slot windows."""

import re

VALID_SLOTS = ("09:00", "10:00", "11:00")
NUMBER_WORDS = {
    "ten": 10,
    "fifteen": 15,
    "twenty": 20,
    "twenty-four": 24,
    "twenty four": 24,
    "thirty": 30,
    "thirty-one": 31,
    "thirty one": 31,
    "thirty-two": 32,
    "thirty two": 32,
    "thirty-three": 33,
    "thirty three": 33,
    "thirty-six": 36,
    "thirty six": 36,
    "forty": 40,
}


def to_hour(hour_str: str, meridiem: str | None) -> int:
    hour = int(hour_str)
    if meridiem:
        m = meridiem.lower()
        if m == "pm" and hour != 12:
            hour += 12
        elif m == "am" and hour == 12:
            hour = 0
    return hour


def extract_seats_offline(text: str) -> int | None:
    match = re.search(
        r"\b(\d{1,3})\s*(?:students?|seats?|people|participants?|learners?)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        value = int(match.group(1))
        if 1 <= value <= 500:
            return value
    lower = text.lower()
    for phrase, value in sorted(NUMBER_WORDS.items(), key=lambda x: -len(x[0])):
        if re.search(
            rf"\b{re.escape(phrase)}\s+(?:students?|seats?|people|participants?)\b",
            lower,
        ):
            return value
    return None


def extract_slots_offline(text: str) -> tuple[list[str], bool]:
    """Return (allowed_slots, unsupported_explicit_time_window)."""
    lower = text.lower()
    range_match = re.search(
        r"(?:between|from)\s+(\d{1,2})(?::00)?\s*(am|pm)?\s+(?:and|to|-)\s+"
        r"(\d{1,2})(?::00)?\s*(am|pm)?",
        lower,
    )
    if range_match:
        start_h = to_hour(range_match.group(1), range_match.group(2) or range_match.group(4))
        end_h = to_hour(range_match.group(3), range_match.group(4))
        if end_h > start_h:
            slots = [
                f"{h:02d}:00"
                for h in range(start_h, end_h)
                if f"{h:02d}:00" in VALID_SLOTS
            ]
            return slots, len(slots) == 0
        return [], True

    found = set()
    saw_explicit = False
    for match in re.finditer(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lower):
        saw_explicit = True
        h = to_hour(match.group(1), match.group(3))
        slot = f"{h:02d}:00"
        if slot in VALID_SLOTS and (match.group(2) in (None, "00")):
            found.add(slot)
    for match in re.finditer(r"\b(\d{2}):(\d{2})\b", lower):
        saw_explicit = True
        slot = f"{match.group(1)}:{match.group(2)}"
        if slot in VALID_SLOTS:
            found.add(slot)
    return sorted(found), (saw_explicit and not found)


def extract_day_offline(text: str) -> str:
    for day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday"):
        if re.search(rf"\b{day}\b", text, flags=re.IGNORECASE):
            return day
    return "Monday"
