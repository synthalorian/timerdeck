from __future__ import annotations

import json
import runpy
from pathlib import Path

import pytest

from timerdeck.cli import build_parser, main, scopes_from_args
from timerdeck.systemd import Systemd, SystemdError

FIXTURES = Path(__file__).parent / "fixtures"

UNIT_FILES = {
    "man-db.service": "show-man-db.service.txt",
    "systemd-tmpfiles-clean.service": "show-tmpfiles-clean.service.txt",
    "queue-worker.service": "show-user-queue-worker.service.txt",
}

EXPECTED_KEYS = {
    "scope",
    "timer",
    "service",
    "next",
    "last",
    "active_state",
    "result",
    "exit_status",
    "duration_s",
    "description",
}


def make_runner(fail: bool = False):
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        calls.append(list(argv))
        if fail:
            raise SystemdError("exit code 5: Unit not found")
        if argv[0] == "systemctl":
            if "list-timers" in argv:
                scope = "user" if "--user" in argv else "system"
                name = "user-list-timers.json" if scope == "user" else "system-list-timers.json"
                return (FIXTURES / name).read_text()
            if "show" in argv:
                unit = argv[argv.index("show") + 1]
                if unit not in UNIT_FILES:
                    raise SystemdError(f"exit code 5: Unit {unit} not found")
                return (FIXTURES / UNIT_FILES[unit]).read_text()
        raise SystemdError(f"unexpected argv: {argv}")

    return runner, calls


def assert_json_rows(out: str, expected_length: int) -> list[dict[str, object]]:
    rows = json.loads(out)
    assert len(rows) == expected_length
    for row in rows:
        assert set(row) == EXPECTED_KEYS
    return rows


def test_json_user_output(capsys):
    runner, _ = make_runner()
    assert main(["--json", "--user"], systemd=Systemd(runner)) == 0
    rows = assert_json_rows(capsys.readouterr().out, 1)
    assert rows[0]["scope"] == "user"
    assert rows[0]["timer"] == "queue-worker.timer"
    assert rows[0]["service"] == "queue-worker.service"


def test_json_system_output(capsys):
    runner, _ = make_runner()
    assert main(["--json", "--system"], systemd=Systemd(runner)) == 0
    rows = assert_json_rows(capsys.readouterr().out, 6)
    for row in rows:
        assert row["scope"] == "system"
    assert rows[0]["timer"] == "man-db.timer"


def test_json_all_output(capsys):
    runner, _ = make_runner()
    assert main(["--json", "--all"], systemd=Systemd(runner)) == 0
    rows = assert_json_rows(capsys.readouterr().out, 7)
    assert rows[0]["scope"] == "user"
    assert rows[0]["timer"] == "queue-worker.timer"
    assert rows[1]["scope"] == "system"
    assert rows[1]["timer"] == "man-db.timer"


def test_scope_flags_reach_runner():
    runner, calls = make_runner()
    main(["--json", "--user"], systemd=Systemd(runner))
    assert calls[0] == ["systemctl", "--user", "list-timers", "--all", "--output=json"]

    runner, calls = make_runner()
    main(["--json", "--system"], systemd=Systemd(runner))
    assert calls[0] == ["systemctl", "list-timers", "--all", "--output=json"]

    runner, calls = make_runner()
    main(["--json", "--all"], systemd=Systemd(runner))
    list_timer_calls = [c for c in calls if "list-timers" in c]
    assert list_timer_calls == [
        ["systemctl", "--user", "list-timers", "--all", "--output=json"],
        ["systemctl", "list-timers", "--all", "--output=json"],
    ]


def test_interactive_mode_delegates_scopes_and_exit_status(monkeypatch):
    calls = []

    def run_app(scopes, systemd):
        calls.append((scopes, systemd))
        return 7

    monkeypatch.setattr("timerdeck.app.run_app", run_app)
    runner, runner_calls = make_runner()
    systemd = Systemd(runner)
    assert main(["--all"], systemd=systemd) == 7
    assert calls == [(["user", "system"], systemd)]
    assert runner_calls == []


def test_user_and_system_are_conflicting():
    with pytest.raises(SystemExit) as exc_info:
        main(["--user", "--system"])
    assert exc_info.value.code == 2


def test_systemd_error(capsys):
    runner, _ = make_runner(fail=True)
    assert main(["--json"], systemd=Systemd(runner)) == 1
    assert capsys.readouterr().err == "timerdeck: exit code 5: Unit not found\n"


def test_version(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0
    assert capsys.readouterr().out.strip() == "timerdeck 0.1.0"


def test_scopes_from_args():
    parser = build_parser()
    assert scopes_from_args(parser.parse_args([])) == ["user"]
    assert scopes_from_args(parser.parse_args(["--user"])) == ["user"]
    assert scopes_from_args(parser.parse_args(["--system"])) == ["system"]
    assert scopes_from_args(parser.parse_args(["--all"])) == ["user", "system"]


def test_module_entry_point_exits_with_cli_status(monkeypatch):
    calls = []

    def fake_main():
        calls.append("called")
        return 3

    monkeypatch.setattr("timerdeck.cli.main", fake_main)
    with pytest.raises(SystemExit) as exc_info:
        runpy.run_module("timerdeck.__main__", run_name="__main__")
    assert exc_info.value.code == 3
    assert calls == ["called"]
