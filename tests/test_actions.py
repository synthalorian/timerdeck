from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from timerdeck.app import TimerDeckApp
from timerdeck.systemd import Systemd, SystemdError

FIXTURES = Path(__file__).parent / "fixtures"

NOW = datetime(2026, 11, 29, 8, 0, 0, tzinfo=UTC)

ACTION_VERBS = ("start", "stop", "enable", "disable")

TARGET_TIMER = "systemd-tmpfiles-clean.timer"


def make_runner(fail_verb: str | None = None):
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        calls.append(list(argv))
        if argv[0] == "systemctl":
            if "list-timers" in argv:
                return (FIXTURES / "system-list-timers.json").read_text()
            if "show" in argv:
                return (FIXTURES / "show-tmpfiles-clean.service.txt").read_text()
            if argv[1] in ACTION_VERBS:
                if argv[1] == fail_verb:
                    raise SystemdError("exit code 5: Unit not found")
                return ""
        if argv[0] == "journalctl":
            return (FIXTURES / "journal-tmpfiles-clean.jsonl").read_text()
        raise SystemdError(f"unexpected argv: {argv}")

    return runner, calls


def make_app(systemd: Systemd) -> TimerDeckApp:
    return TimerDeckApp(
        scopes=["system"],
        systemd=systemd,
        refresh_seconds=3600,
        journal_seconds=3600,
        journal_lines=100,
        now=lambda: NOW,
    )


def list_timer_calls(calls: list[list[str]]) -> list[list[str]]:
    return [call for call in calls if "list-timers" in call]


def action_calls(calls: list[list[str]]) -> list[list[str]]:
    return [call for call in calls if call[0] == "systemctl" and call[1] in ACTION_VERBS]


async def move_to_target_row(pilot, app: TimerDeckApp) -> None:
    index = next(i for i, row in enumerate(app.rows) if row.timer.unit == TARGET_TIMER)
    for _ in range(index):
        await pilot.press("down")
        await pilot.pause()


@pytest.mark.asyncio
async def test_run_now_starts_service():
    runner, calls = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        await move_to_target_row(pilot, app)
        await pilot.press("t")
        await pilot.pause()
        await pilot.press("y")
        await pilot.pause()
    assert ["systemctl", "start", "systemd-tmpfiles-clean.service"] in action_calls(calls)


@pytest.mark.asyncio
async def test_timer_action_verbs():
    for key, verb in [
        ("s", "start"),
        ("x", "stop"),
        ("e", "enable"),
        ("d", "disable"),
    ]:
        runner, calls = make_runner()
        app = make_app(Systemd(runner))
        async with app.run_test() as pilot:
            await move_to_target_row(pilot, app)
            await pilot.press(key)
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
        assert ["systemctl", verb, TARGET_TIMER] in action_calls(calls)


@pytest.mark.asyncio
async def test_decline_send_no_action():
    for key in ["n", "escape"]:
        runner, calls = make_runner()
        app = make_app(Systemd(runner))
        async with app.run_test() as pilot:
            await move_to_target_row(pilot, app)
            await pilot.press("t")
            await pilot.pause()
            await pilot.press(key)
            await pilot.pause()
        assert action_calls(calls) == []


@pytest.mark.asyncio
async def test_systemd_error_leaves_app_running():
    runner, calls = make_runner(fail_verb="start")
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        await move_to_target_row(pilot, app)
        await pilot.press("t")
        await pilot.pause()
        await pilot.press("y")
        await pilot.pause()
        # The failed action must not trigger a reload.
        assert len(list_timer_calls(calls)) == 1
        # The app is still running and responsive: a manual reload works.
        await pilot.press("r")
        await pilot.pause()
        assert len(list_timer_calls(calls)) == 2


@pytest.mark.asyncio
async def test_successful_action_reloads():
    runner, calls = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        await move_to_target_row(pilot, app)
        await pilot.press("t")
        await pilot.pause()
        await pilot.press("y")
        await pilot.pause()
    assert len(list_timer_calls(calls)) == 2
