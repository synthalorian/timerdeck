from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from textual.widgets import RichLog

from timerdeck.app import TimerDeckApp
from timerdeck.systemd import Systemd, SystemdError

FIXTURES = Path(__file__).parent / "fixtures"

NOW = datetime(2026, 11, 29, 8, 0, 0, tzinfo=UTC)


def make_runner(fail_list_timers: bool = False, fail_status: bool = False):
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        calls.append(list(argv))
        if argv[0] == "systemctl":
            if "list-timers" in argv:
                if fail_list_timers:
                    raise SystemdError("exit code 5: Unit not found")
                return (FIXTURES / "system-list-timers.json").read_text()
            if "show" in argv:
                if fail_status:
                    raise SystemdError("exit code 5: Unit not found")
                return (FIXTURES / "show-tmpfiles-clean.service.txt").read_text()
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


def journal_text(journal: RichLog) -> str:
    return "\n".join("".join(segment.text for segment in line) for line in journal.lines)


def list_timer_calls(calls: list[list[str]]) -> list[list[str]]:
    return [call for call in calls if "list-timers" in call]


@pytest.mark.asyncio
async def test_table_row_count_matches_fixture():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test():
        assert len(app.rows) == 6
        assert app.table.row_count == 6


@pytest.mark.asyncio
async def test_detail_pane_mentions_service_description():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test():
        rendered = str(app.query_one("#detail").render())
        assert "Cleanup of Temporary Directories" in rendered
        assert "systemd-tmpfiles-clean.service" in rendered


@pytest.mark.asyncio
async def test_detail_pane_render_contains_service_description():
    """The detail pane must actually re-render, not just hold the text attribute."""
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test():
        rendered = str(app.query_one("#detail").render())
        assert "Cleanup of Temporary Directories" in rendered
        assert "systemd-tmpfiles-clean.service" in rendered


@pytest.mark.asyncio
async def test_journal_has_lines():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test():
        assert len(app.journal.lines) == 7
        text = journal_text(app.journal)
        assert "systemd[1]: Starting Cleanup of Temporary Directories..." in text
        assert "demo[42]: hi" in text


@pytest.mark.asyncio
async def test_journal_poll_includes_new_entry_with_same_timestamp():
    entries = ['{"__REALTIME_TIMESTAMP":"1795940793736894","MESSAGE":"first"}']

    def runner(argv: list[str]) -> str:
        if argv[0] == "systemctl" and "list-timers" in argv:
            return (FIXTURES / "system-list-timers.json").read_text()
        if argv[0] == "systemctl" and "show" in argv:
            return (FIXTURES / "show-tmpfiles-clean.service.txt").read_text()
        if argv[0] == "journalctl":
            return "\n".join(entries)
        raise SystemdError(f"unexpected argv: {argv}")

    app = make_app(Systemd(runner))
    async with app.run_test():
        entries.append('{"__REALTIME_TIMESTAMP":"1795940793736894","MESSAGE":"second"}')
        app.poll_journal()
        app.poll_journal()
        text = journal_text(app.journal)
        assert text.count("first") == 1
        assert text.count("second") == 1


@pytest.mark.asyncio
async def test_filter_narrows_rows():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        assert app.table.row_count == 6
        await pilot.press("/")
        await pilot.press("t", "m", "p", "f", "i", "l", "e", "s")
        assert app.table.row_count == 1
        row = app.table.get_row_at(0)
        assert row[1] == "systemd-tmpfiles-clean.timer"


@pytest.mark.asyncio
async def test_escape_restores_all_rows():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        await pilot.press("/")
        await pilot.press("t", "m", "p", "f", "i", "l", "e", "s")
        assert app.table.row_count == 1
        await pilot.press("escape")
        assert app.table.row_count == 6


@pytest.mark.asyncio
async def test_systemd_error_shown_in_detail():
    runner, _ = make_runner(fail_list_timers=True)
    app = make_app(Systemd(runner))
    async with app.run_test():
        rendered = str(app.query_one("#detail").render())
        assert "exit code 5" in rendered
        assert app.table.row_count == 0


@pytest.mark.asyncio
async def test_missing_status_shown_in_detail():
    runner, _ = make_runner(fail_status=True)
    app = make_app(Systemd(runner))
    async with app.run_test():
        rendered = str(app.query_one("#detail").render())
        assert "No status available for this unit." in rendered
        assert app.table.row_count == 6


@pytest.mark.asyncio
async def test_reload_calls_list_timers_again():
    runner, calls = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        assert len(list_timer_calls(calls)) == 1
        await pilot.press("r")
        assert len(list_timer_calls(calls)) == 2


@pytest.mark.asyncio
async def test_reload_keeps_filter():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        assert app.table.row_count == 6
        await pilot.press("/")
        await pilot.press("t", "m", "p", "f", "i", "l", "e", "s")
        assert app.table.row_count == 1
        app.reload()
        assert app.table.row_count == 1
        row = app.table.get_row_at(0)
        assert row[1] == "systemd-tmpfiles-clean.timer"


@pytest.mark.asyncio
async def test_reload_preserves_selected_row():
    runner, _ = make_runner()
    app = make_app(Systemd(runner))
    async with app.run_test() as pilot:
        target = "systemd-tmpfiles-clean.timer"
        target_index = next(i for i, row in enumerate(app.rows) if row.timer.unit == target)
        for _ in range(target_index):
            await pilot.press("down")
            await pilot.pause()
        assert app.table.get_row_at(app.table.cursor_row)[1] == target

        app.reload()
        await pilot.pause()

        assert app.table.cursor_row == target_index
        assert app.table.get_row_at(app.table.cursor_row)[1] == target
