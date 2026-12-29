from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import subprocess

import pytest

from timerdeck.systemd import Systemd, SystemdError, default_runner

FIXTURES = Path(__file__).parent / "fixtures"

UNIT_FILES = {
    "man-db.service": "show-man-db.service.txt",
    "systemd-tmpfiles-clean.service": "show-tmpfiles-clean.service.txt",
    "systemd-tmpfiles-clean.timer": "show-tmpfiles-clean.timer.txt",
    "queue-worker.service": "show-user-queue-worker.service.txt",
    "backup-sync.service": "show-failed.service.txt",
}


@pytest.mark.parametrize(
    ("error", "match"),
    [
        (FileNotFoundError(2, "No such file or directory"), "could not execute systemctl"),
        (subprocess.TimeoutExpired(["systemctl"], 15), "timed out after 15s"),
    ],
)
def test_default_runner_wraps_process_errors(monkeypatch, error, match):
    def fail_run(*args, **kwargs):
        raise error

    monkeypatch.setattr(subprocess, "run", fail_run)
    with pytest.raises(SystemdError, match=match):
        default_runner(["systemctl", "list-timers"])


def make_runner(
    system_fixtures: str = "system-list-timers.json",
    fail_units: set[str] | None = None,
):
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        calls.append(list(argv))
        if argv[0] == "systemctl":
            if "list-timers" in argv:
                scope = "user" if "--user" in argv else "system"
                name = "user-list-timers.json" if scope == "user" else system_fixtures
                return (FIXTURES / name).read_text()
            if "show" in argv:
                unit = argv[argv.index("show") + 1]
                if unit in (fail_units or set()):
                    raise SystemdError("exit code 5: Unit not found")
                return (FIXTURES / UNIT_FILES[unit]).read_text()
        if argv[0] == "journalctl":
            return (FIXTURES / "journal-tmpfiles-clean.jsonl").read_text()
        raise SystemdError(f"unexpected argv: {argv}")

    return runner, calls


def test_list_timers_user_argv():
    runner, calls = make_runner()
    Systemd(runner).list_timers("user")
    assert calls == [["systemctl", "--user", "list-timers", "--all", "--output=json"]]


def test_list_timers_system_argv():
    runner, calls = make_runner()
    Systemd(runner).list_timers("system")
    assert calls == [["systemctl", "list-timers", "--all", "--output=json"]]


def test_status_argv():
    runner, calls = make_runner()
    Systemd(runner).status("man-db.service", "user")
    assert calls == [
        [
            "systemctl",
            "--user",
            "show",
            "man-db.service",
            "-p",
            "Id,Description,LoadState,ActiveState,SubState,UnitFileState,Result,ExecMainStatus,ExecMainCode,"
            "ExecMainStartTimestamp,ExecMainExitTimestamp,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic",
        ]
    ]


def test_journal_argv():
    runner, calls = make_runner()
    Systemd(runner).journal("systemd-tmpfiles-clean.service", "system", lines=20)
    assert calls == [
        [
            "journalctl",
            "-u",
            "systemd-tmpfiles-clean.service",
            "-o",
            "json",
            "-n",
            "20",
            "--no-pager",
        ]
    ]


def test_journal_entries():
    runner, _ = make_runner()
    entries = Systemd(runner).journal("systemd-tmpfiles-clean.service", "system", lines=50)
    assert len(entries) == 7
    assert entries[-1].message == "hi\ufffd"


def test_collect_ordering_none_next_last_and_status_error():
    runner, _ = make_runner(
        system_fixtures="never-run-list-timers.json", fail_units={"backup-sync.service"}
    )
    sd = Systemd(runner)
    rows = sd.collect(["system", "user"])
    assert [row.timer.unit for row in rows] == ["queue-worker.timer", "backup-sync.timer"]
    assert rows[0].status is not None
    assert rows[0].status.id == "queue-worker.service"
    assert rows[1].timer.next is None
    assert rows[1].status is None


def _recording_runner() -> tuple[list[list[str]], Callable[[list[str]], str]]:
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        calls.append(list(argv))
        return ""

    return calls, runner


def test_action_argv_system_scope():
    calls, runner = _recording_runner()
    Systemd(runner).action("start", "systemd-tmpfiles-clean.service", "system")
    assert calls == [["systemctl", "start", "systemd-tmpfiles-clean.service"]]


def test_action_argv_user_scope():
    calls, runner = _recording_runner()
    Systemd(runner).action("enable", "queue-worker.timer", "user")
    assert calls == [["systemctl", "--user", "enable", "queue-worker.timer"]]


def test_action_rejects_unknown_verb():
    calls, runner = _recording_runner()
    with pytest.raises(ValueError):
        Systemd(runner).action("restart", "systemd-tmpfiles-clean.service", "system")
    assert calls == []
