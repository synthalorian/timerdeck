from __future__ import annotations

import json
from datetime import UTC, datetime

from .model import JournalEntry, Timer, UnitStatus

_TIMESTAMP_FORMAT = "%a %Y-%m-%d %H:%M:%S"


def usec_to_datetime(value: int | None) -> datetime | None:
    """Microseconds since the epoch as a timezone-aware UTC datetime, or None."""
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        return None
    seconds, micros = divmod(value, 1_000_000)
    try:
        return datetime.fromtimestamp(seconds, tz=UTC).replace(microsecond=micros)
    except (OverflowError, OSError, ValueError):
        return None


def parse_list_timers(text: str, scope: str) -> list[Timer]:
    """Parse `systemctl list-timers --output=json` output into Timers."""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    timers = []
    for item in data:
        if not isinstance(item, dict):
            continue
        timers.append(
            Timer(
                scope=scope,
                unit=item.get("unit", ""),
                activates=item.get("activates", ""),
                next=usec_to_datetime(item.get("next")),
                last=usec_to_datetime(item.get("last")),
            )
        )
    return timers


def parse_show(text: str) -> dict[str, str]:
    """Parse `systemctl show` KEY=VALUE output, splitting on the first '='."""
    props: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        props[key.strip()] = value.strip()
    return props


def _parse_timestamp(value: str) -> datetime | None:
    """Parse 'Sat 2026-11-28 03:00:00 EST' by dropping the zone word, treating
    the remaining wall time as local time."""
    if not value:
        return None
    parts = value.split()
    if len(parts) < 3:
        return None
    try:
        naive = datetime.strptime(" ".join(parts[:3]), _TIMESTAMP_FORMAT)
    except ValueError:
        return None
    return naive.astimezone()


def parse_unit_status(props: dict[str, str]) -> UnitStatus:
    """Build a UnitStatus from `systemctl show` properties."""
    code = props.get("ExecMainCode", "")
    status = props.get("ExecMainStatus", "")
    exit_status: int | None = None
    if code and code != "0" and status:
        try:
            exit_status = int(status)
        except ValueError:
            exit_status = None

    start_mono = props.get("ExecMainStartTimestampMonotonic", "")
    exit_mono = props.get("ExecMainExitTimestampMonotonic", "")
    duration_s: float | None = None
    if start_mono and exit_mono:
        try:
            start = int(start_mono)
            exit_ = int(exit_mono)
        except ValueError:
            duration_s = None
        else:
            if start > 0 and exit_ > 0 and exit_ >= start:
                duration_s = round((exit_ - start) / 1_000_000, 3)

    return UnitStatus(
        id=props.get("Id", ""),
        description=props.get("Description", ""),
        load_state=props.get("LoadState", ""),
        active_state=props.get("ActiveState", ""),
        sub_state=props.get("SubState", ""),
        unit_file_state=props.get("UnitFileState", ""),
        result=props.get("Result", ""),
        exit_status=exit_status,
        started=_parse_timestamp(props.get("ExecMainStartTimestamp", "")),
        exited=_parse_timestamp(props.get("ExecMainExitTimestamp", "")),
        duration_s=duration_s,
    )


def parse_journal(text: str) -> list[JournalEntry]:
    """Parse `journalctl -o json` output, one JSON object per line."""
    entries: list[JournalEntry] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(obj, dict):
            continue
        raw_ts = obj.get("__REALTIME_TIMESTAMP")
        if isinstance(raw_ts, str):
            try:
                raw_ts = int(raw_ts)
            except ValueError:
                raw_ts = None
        time = usec_to_datetime(raw_ts)
        if time is None:
            continue

        priority = 6
        raw_priority = obj.get("PRIORITY", 6)
        try:
            priority = int(raw_priority)
        except (TypeError, ValueError):
            priority = 6

        pid = None
        raw_pid = obj.get("_PID")
        if isinstance(raw_pid, int) and not isinstance(raw_pid, bool):
            pid = raw_pid
        elif isinstance(raw_pid, str):
            try:
                pid = int(raw_pid)
            except ValueError:
                pid = None

        message = obj.get("MESSAGE", "")
        if isinstance(message, list):
            try:
                message = bytes(message).decode("utf-8", errors="replace")
            except (TypeError, ValueError):
                message = ""
        elif not isinstance(message, str):
            message = ""

        entries.append(
            JournalEntry(
                time=time,
                priority=priority,
                identifier=obj.get("SYSLOG_IDENTIFIER", "") or "",
                pid=pid,
                message=message,
            )
        )
    return entries
