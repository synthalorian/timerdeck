from __future__ import annotations

import subprocess
from collections.abc import Callable
from datetime import datetime

from .model import JournalEntry, Timer, TimerRow, UnitStatus
from .parse import parse_journal, parse_list_timers, parse_show, parse_unit_status

Runner = Callable[[list[str]], str]

ACTIONS = ("start", "stop", "enable", "disable")

SHOW_PROPS = [
    "Id",
    "Description",
    "LoadState",
    "ActiveState",
    "SubState",
    "UnitFileState",
    "Result",
    "ExecMainStatus",
    "ExecMainCode",
    "ExecMainStartTimestamp",
    "ExecMainExitTimestamp",
    "ExecMainStartTimestampMonotonic",
    "ExecMainExitTimestampMonotonic",
]


class SystemdError(Exception):
    pass


def default_runner(argv: list[str]) -> str:
    try:
        result = subprocess.run(argv, capture_output=True, text=True, check=False, timeout=15)
    except subprocess.TimeoutExpired as exc:
        raise SystemdError(f"{argv[0]} timed out after {exc.timeout}s") from exc
    except OSError as exc:
        raise SystemdError(f"could not execute {argv[0]}: {exc}") from exc
    if result.returncode != 0:
        raise SystemdError(f"exit code {result.returncode}: {result.stderr.strip()}")
    return result.stdout


class Systemd:
    def __init__(self, runner: Runner = default_runner) -> None:
        self.runner = runner

    def _scope_flags(self, scope: str) -> list[str]:
        return ["--user"] if scope == "user" else []

    def list_timers(self, scope: str) -> list[Timer]:
        argv = ["systemctl", *self._scope_flags(scope), "list-timers", "--all", "--output=json"]
        return parse_list_timers(self.runner(argv), scope)

    def status(self, unit: str, scope: str) -> UnitStatus:
        argv = ["systemctl", *self._scope_flags(scope), "show", unit, "-p", ",".join(SHOW_PROPS)]
        return parse_unit_status(parse_show(self.runner(argv)))

    def journal(self, unit: str, scope: str, lines: int = 50) -> list[JournalEntry]:
        argv = [
            "journalctl",
            *self._scope_flags(scope),
            "-u",
            unit,
            "-o",
            "json",
            "-n",
            str(lines),
            "--no-pager",
        ]
        return parse_journal(self.runner(argv))

    def action(self, verb: str, unit: str, scope: str) -> None:
        if verb not in ACTIONS:
            raise ValueError(f"unknown verb {verb!r}; expected one of {ACTIONS}")
        argv = ["systemctl", *self._scope_flags(scope), verb, unit]
        self.runner(argv)

    def collect(self, scopes: list[str]) -> list[TimerRow]:
        rows: list[TimerRow] = []
        for scope in scopes:
            for timer in self.list_timers(scope):
                try:
                    status = self.status(timer.activates, scope)
                except SystemdError:
                    status = None
                rows.append(TimerRow(timer=timer, status=status))
        rows.sort(key=_sort_key)
        return rows


def _sort_key(row: TimerRow) -> tuple[bool, datetime, str]:
    next_ = row.timer.next
    return (next_ is None, next_ if next_ is not None else datetime.min, row.timer.unit)
