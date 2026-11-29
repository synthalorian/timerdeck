from __future__ import annotations

from datetime import datetime

from .model import TimerRow

_MINUTE = 60
_HOUR = 60 * 60
_DAY = 24 * _HOUR


def format_relative(dt: datetime | None, now: datetime) -> str:
    """Format `dt` relative to `now`.

    None becomes "-". Future datetimes are prefixed with "in " (e.g. "in 45s",
    "in 12m", "in 3h 5m", "in 2d 4h"); past datetimes are suffixed with
    " ago" (e.g. "45s ago", "12m ago", "3h 5m ago", "2d 4h ago").
    """
    if dt is None:
        return "-"
    seconds = int(abs((dt - now).total_seconds()))
    if seconds < _MINUTE:
        unit = f"{seconds}s"
    elif seconds < _HOUR:
        unit = f"{seconds // _MINUTE}m"
    elif seconds < _DAY:
        unit = f"{seconds // _HOUR}h {seconds % _HOUR // _MINUTE}m"
    else:
        unit = f"{seconds // _DAY}d {seconds % _DAY // _HOUR}h"
    return f"in {unit}" if dt >= now else f"{unit} ago"


def format_duration(seconds: float | None) -> str:
    """Format a duration in seconds, or "-" for None."""
    if seconds is None:
        return "-"
    if seconds < 10:
        return f"{seconds:.2f}s"
    if seconds < 60:
        return f"{int(seconds)}s"
    if seconds < 3600:
        total = int(seconds)
        return f"{total // 60}m {total % 60}s"
    total = int(seconds)
    return f"{total // 3600}h {total % 3600 // 60}m"


def row_cells(row: TimerRow, now: datetime) -> tuple[str, ...]:
    """Table cells for a row, in column order:
    scope, timer unit, next (relative), last (relative), result, exit, duration."""
    timer = row.timer
    status = row.status
    result = status.result if status is not None else ""
    exit_status = status.exit_status if status is not None else None
    duration = status.duration_s if status is not None else None
    return (
        timer.scope,
        timer.unit,
        format_relative(timer.next, now),
        format_relative(timer.last, now),
        result if result else "-",
        str(exit_status) if exit_status is not None else "-",
        format_duration(duration),
    )


def matches_filter(row: TimerRow, text: str) -> bool:
    """Case-insensitive substring match on timer unit, service unit, or status
    description. Empty text matches everything."""
    if not text:
        return True
    needle = text.casefold()
    fields = [row.timer.unit, row.timer.activates]
    if row.status is not None:
        fields.append(row.status.description)
    return any(needle in field.casefold() for field in fields)
