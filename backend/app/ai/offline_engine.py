"""Deterministic offline parser for student counts, days, and Monday slot windows."""

import re

VALID_SLOTS = ("09:00", "10:00", "11:00")
NUMBER_WORDS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
    range(20),
))
NUMBER_WORDS.update(dict(zip(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)
)))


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
        r"(?<![\w.-])(-?\d+)\s*(?:students?|seats?|people|participants?|learners?)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        value = int(match.group(1))
        if 1 <= value <= 500:
            return value
        raise ValueError("Student count must be between 1 and 500.")
    word = "(?:" + "|".join([*NUMBER_WORDS, "hundred", "thousand", "and"]) + ")"
    match = re.search(rf"\b({word}(?:[ -]+{word})*)\s+(?:students?|seats?|people|participants?|learners?)\b", text.lower())
    if match:
        value = 0
        for token in re.split(r"[ -]+", match.group(1)):
            if token == "hundred":
                value = max(value, 1) * 100
            elif token == "thousand":
                value = max(value, 1) * 1000
            elif token != "and":
                value += NUMBER_WORDS[token]
        if not 1 <= value <= 500:
            raise ValueError("Student count must be between 1 and 500.")
        return value
    return None


def extract_slots_offline(text: str) -> tuple[list[str], bool]:
    """Return (allowed_slots, unsupported_explicit_time_window)."""
    lower = text.lower()
    if re.search(r"\b(?:afternoon|evening|night|midnight)\b", lower) or re.search(
        r"(?<!before\s)\bnoon\b", lower
    ):
        return [], True
    clock = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?"
    range_match = re.search(
        rf"\b(?:(between|from)\s+)?{clock}\s*(?:and|to|[-–—])\s*{clock}\b",
        lower,
    )
    if range_match:
        prefix, sh, sm, sa, eh, em, ea = range_match.groups()
        # Require time context (prefix, minutes, or meridiem) so bare age ranges like "9-10" don't match.
        if prefix or sm or em or sa or ea:
            start = _minutes(sh, sm, sa or ea)
            end = _minutes(eh, em, ea or sa)
            if start is None or end is None or end <= start:
                return [], True
            slots = [slot for slot in VALID_SLOTS if start <= int(slot[:2]) * 60 and int(slot[:2]) * 60 + 60 <= end]
            return slots, not slots

    found = set()
    saw_explicit = False
    unsupported = False
    for match in re.finditer(rf"\b{clock}\b", lower):
        hour, minute, meridiem = match.groups()
        if minute is None and meridiem is None:
            if not re.search(r"\bat\s*$", lower[:match.start()]):
                continue
        saw_explicit = True
        minutes = _minutes(hour, minute, meridiem)
        slot = f"{minutes // 60:02d}:00" if minutes is not None else ""
        if slot in VALID_SLOTS and minutes % 60 == 0:
            found.add(slot)
        else:
            unsupported = True
    return sorted(found), unsupported or (saw_explicit and not found)


def _minutes(hour: str, minute: str | None, meridiem: str | None) -> int | None:
    h, m = int(hour), int(minute or 0)
    if m > 59 or (meridiem and not 1 <= h <= 12) or (not meridiem and h > 23):
        return None
    return to_hour(hour, meridiem) * 60 + m


def extract_day_offline(text: str) -> str:
    for day in ("Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Monday"):
        if re.search(rf"\b{day}\b", text, flags=re.IGNORECASE):
            return day
    return "Monday"
