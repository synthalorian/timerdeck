from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from timerdeck import theme
from timerdeck.app import TimerDeckApp
from timerdeck.systemd import Systemd, SystemdError

FIXTURES = Path(__file__).parent / "fixtures"

NOW = datetime(2026, 11, 29, 8, 0, 0, tzinfo=UTC)


def make_runner():
    def runner(argv: list[str]) -> str:
        if argv[0] == "systemctl":
            if "list-timers" in argv:
                return (FIXTURES / "system-list-timers.json").read_text()
            if "show" in argv:
                return (FIXTURES / "show-tmpfiles-clean.service.txt").read_text()
        if argv[0] == "journalctl":
            return (FIXTURES / "journal-tmpfiles-clean.jsonl").read_text()
        raise SystemdError(f"unexpected argv: {argv}")

    return runner


def test_color_constants():
    assert theme.BACKGROUND == "#101014"
    assert theme.CYAN == "#00f0ff"
    assert theme.PURPLE == "#b57bff"
    assert theme.SURFACE == "#1a1a24"
    assert theme.TEXT == "#e6e6f0"
    assert theme.MUTED == "#7a7a90"
    assert theme.ERROR == "#ff4f8b"
    assert theme.OK == "#3dffa8"


def test_app_css_contains_core_colors():
    assert theme.BACKGROUND in theme.APP_CSS
    assert theme.CYAN in theme.APP_CSS
    assert theme.PURPLE in theme.APP_CSS


def test_app_css_targets_key_widgets():
    css = theme.APP_CSS
    for selector in ["Screen", "#timers", "#detail", "#journal", "#filter", ".hidden"]:
        assert selector in css


@pytest.mark.asyncio
async def test_app_mounts_with_theme():
    runner = make_runner()
    app = TimerDeckApp(
        scopes=["system"],
        systemd=Systemd(runner),
        refresh_seconds=3600,
        journal_seconds=3600,
        journal_lines=100,
        now=lambda: NOW,
    )
    async with app.run_test():
        assert app.title == "timerdeck"
        assert app.query_one("#timers").border_title == "timers"
        assert app.query_one("#detail").border_title == "unit"
        assert app.query_one("#journal").border_title == "journal"
