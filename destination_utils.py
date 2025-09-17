"""Utility helpers for working with destination data structures."""

from __future__ import annotations

from typing import Any, Iterable, List, Optional, Tuple


def _clean_string(value: Optional[str]) -> Optional[str]:
    """Return a stripped string or ``None`` if empty/invalid."""
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned or None


def extract_destination_name(destination: Any) -> Optional[str]:
    """Extract a human-readable destination name from various structures."""
    if destination is None:
        return None

    # Tuples/lists may contain day numbers followed by the name.
    if isinstance(destination, (list, tuple)):
        # Prefer the last string entry which is usually the location name.
        for item in reversed(destination):
            cleaned = extract_destination_name(item)
            if cleaned:
                return cleaned
        return None

    # Dictionaries may contain a handful of common keys.
    if isinstance(destination, dict):
        for key in ("name", "destination", "city", "title"):
            cleaned = _clean_string(destination.get(key))
            if cleaned:
                return cleaned
        return None

    # Dataclass-like objects sometimes expose helpful attributes.
    for attr in ("name", "destination", "city", "title"):
        if hasattr(destination, attr):
            cleaned = _clean_string(getattr(destination, attr))
            if cleaned:
                return cleaned

    if isinstance(destination, str):
        return _clean_string(destination)

    try:
        as_str = str(destination).strip()
    except Exception:
        return None

    return as_str or None


def extract_destination_day(destination: Any) -> Optional[int]:
    """Extract the day/sequence number from a destination entry if present."""
    if isinstance(destination, (list, tuple)):
        for item in destination:
            day = extract_destination_day(item)
            if day is not None:
                return day
        return None

    if isinstance(destination, dict):
        for key in ("day", "day_number", "seq_no", "sequence"):
            value = destination.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)
        return None

    for attr in ("day", "day_number", "seq_no", "sequence"):
        if hasattr(destination, attr):
            value = getattr(destination, attr)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

    return None


def normalize_destination_names(destinations: Iterable[Any]) -> List[str]:
    """Return a list of cleaned destination names."""
    normalized: List[str] = []

    for entry in destinations or []:
        name = extract_destination_name(entry)
        if name:
            normalized.append(name)

    return normalized


def normalize_destination_pairs(destinations: Iterable[Any]) -> List[Tuple[int, str]]:
    """Return ``(day, name)`` tuples for destination entries.

    If the source data does not include explicit day numbers the function
    assigns sequential values starting at ``1``.
    """
    normalized: List[Tuple[int, str]] = []
    next_day = 1

    for entry in destinations or []:
        name = extract_destination_name(entry)
        if not name:
            continue

        day = extract_destination_day(entry)
        if day is None:
            day = next_day
        next_day = max(next_day, day + 1)

        normalized.append((day, name))

    return normalized


__all__ = [
    "extract_destination_day",
    "extract_destination_name",
    "normalize_destination_names",
    "normalize_destination_pairs",
]
