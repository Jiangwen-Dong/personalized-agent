"""Bind a proposed scheduling action to explicit text in the current request."""

import re


TIME = re.compile(r"(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d(?!\d)|(?<!\d)24:00(?!\d)", re.ASCII)
DURATION = re.compile(r"(?<![\d.])([1-9][0-9]{0,3})[\s-]*(minutes?|mins?\b|hours?|hrs?\b|分钟|小时)", re.I)
ASK = ("Please provide one working window, all busy intervals and a duration. "
       "For example, 09:00–12:00, busy 09:30–10:00, 45 minutes. Use ‘busy none’ for a free window.")


def explicit_schedule(prompt):
    """Support one window followed by a complete busy list. Abstain on ambiguity.

    Never use an old chat, a retrieved note or an invented time as a calendar.
    """
    times = list(TIME.finditer(prompt))
    if len(times) < 2 or len(times) % 2:
        return None
    words = prompt.casefold()
    after = words[times[1].end():times[2].start() if len(times) > 2 else None]
    if len(times) > 2:
        if not re.search(r"\b(busy|except|occupied|blocked|unavailable|booked)\b|除|忙|占用|有会|会议", after):
            return None
    elif not re.search(r"\bbusy\s*:?\s*none\b|\bno (?:other )?(?:meetings|busy|conflicts)|无占用", after):
        return None
    durations = DURATION.findall(words)
    if len(durations) == 1:
        amount, unit = durations[0]
        minutes = int(amount) * (60 if unit.startswith("h") or unit == "小时" else 1)
    elif not durations and re.search(r"\b(?:an?|one|first)(?: uninterrupted)? hour\b", words):
        minutes = 60
    elif not durations and re.fullmatch(r"slot [1-9]\d{0,3} .+", words):
        minutes = int(words.split()[1])
    else:
        return None
    values = [match.group() for match in times]
    return {"start": values[0], "end": values[1], "minutes": minutes,
            "busy": [a + "-" + b for a, b in zip(values[2::2], values[3::2])]}
