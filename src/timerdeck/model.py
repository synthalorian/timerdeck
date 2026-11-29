from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Timer:
    scope: str
    unit: str
    activates: str
    next: datetime | None
    last: datetime | None


@dataclass(frozen=True)
class UnitStatus:
    id: str
    description: str
    load_state: str
    active_state: str
    sub_state: str
    unit_file_state: str
    result: str
    exit_status: int | None
    started: datetime | None
    exited: datetime | None
    duration_s: float | None


@dataclass(frozen=True)
class JournalEntry:
    time: datetime
    priority: int
    identifier: str
    pid: int | None
    message: str


@dataclass(frozen=True)
class TimerRow:
    timer: Timer
    status: UnitStatus | None

    def to_dict(self) -> dict[str, object]:
        return {
            "scope": self.timer.scope,
            "timer": self.timer.unit,
            "service": self.timer.activates,
            "next": self.timer.next.isoformat() if self.timer.next is not None else None,
            "last": self.timer.last.isoformat() if self.timer.last is not None else None,
            "active_state": self.status.active_state if self.status is not None else None,
            "result": self.status.result if self.status is not None else None,
            "exit_status": self.status.exit_status if self.status is not None else None,
            "duration_s": self.status.duration_s if self.status is not None else None,
            "description": self.status.description if self.status is not None else None,
        }
