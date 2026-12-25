"""Listings as programmes. Nothing in here knows about Home Assistant."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class Programme:
    """One programme on one channel, with its times in UTC."""

    channel: str
    start: datetime
    end: datetime
    title: str
    episode: str | None = None
    description: str | None = None
    image: str | None = None
    new: bool = False
    repeat: bool = False


def _time(text: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def _episode(row: dict[str, Any]) -> str | None:
    """Season, number and name, as far as they are known: ``S2E5, The Visit``."""
    e = row.get("episode")
    e = e if isinstance(e, dict) else {}
    season, number = e.get("season"), e.get("number")
    parts = [f"S{season}E{number}" if isinstance(season, int) and isinstance(number, int) else None, row.get("sub_title") or e.get("name")]
    return ", ".join(str(p) for p in parts if p) or None


def programme(row: dict[str, Any]) -> Programme | None:
    """One listing, or None when it has no times or title."""
    start, end = _time(row.get("start")), _time(row.get("stop"))
    if not start or not end or end <= start or not row.get("title") or not row.get("channel"):
        return None
    flags = row.get("flags")
    flags = flags if isinstance(flags, dict) else {}
    image = row.get("image")
    return Programme(
        str(row["channel"]), start, end, str(row["title"]), _episode(row), row.get("description") or None,
        image if isinstance(image, str) and image.startswith("https://") else None, bool(flags.get("new")), bool(flags.get("repeat")),
    )


def by_channel(rows: Iterable[dict[str, Any]]) -> dict[str, list[Programme]]:
    """Every channel's programmes in order, each once."""
    found: dict[tuple[str, datetime], Programme] = {}
    for row in rows:
        if p := programme(row):
            found[(p.channel, p.start)] = p
    out: dict[str, list[Programme]] = {}
    for key in sorted(found):
        out.setdefault(key[0], []).append(found[key])
    return out


def on_at(programmes: list[Programme], when: datetime) -> tuple[Programme | None, Programme | None]:
    """What is on at a time, and what comes after it."""
    # When two overlap, the one that started last is on.
    now = next((p for p in reversed(programmes) if p.start <= when < p.end), None)
    return now, next((p for p in programmes if p.start > when), None)


def next_change(programmes: list[Programme], when: datetime) -> datetime | None:
    """When what is on changes next."""
    return min((t for p in programmes for t in (p.start, p.end) if t > when), default=None)
