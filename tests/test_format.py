from __future__ import annotations

from datetime import UTC, datetime, timedelta

from timerdeck.format import (
    format_duration,
    format_relative,
    matches_filter,
    row_cells,
)
from timerdeck.model import Timer, TimerRow, UnitStatus

NOW = datetime(2026, 11, 29, 8, 0, 0, tzinfo=UTC)


def make_row(
    unit: str = "demo.timer",
    service: str = "demo.service",
    scope: str = "system",
    next_: datetime | None = None,
    last: datetime | None = None,
    status: UnitStatus | None = None,
) -> TimerRow:
    timer = Timer(scope=scope, unit=unit, activates=service, next=next_, last=last)
    return TimerRow(timer=timer, status=status)


def make_status(
    result: str = "success",
    exit_status: int | None = 0,
    duration_s: float | None = 0.06,
    description: str = "Demo service",
) -> UnitStatus:
    return UnitStatus(
        id="demo.service",
        description=description,
        load_state="loaded",
        active_state="inactive",
        sub_state="dead",
        unit_file_state="enabled",
        result=result,
        exit_status=exit_status,
        started=None,
        exited=None,
        duration_s=duration_s,
    )


def test_format_relative_none():
    assert format_relative(None, NOW) == "-"


def test_format_relative_now():
    assert format_relative(NOW, NOW) == "0s ago"


def test_format_relative_future():
    assert format_relative(NOW + timedelta(seconds=45), NOW) == "in 45s"
    assert format_relative(NOW + timedelta(minutes=12), NOW) == "in 12m"
    assert format_relative(NOW + timedelta(hours=3, minutes=5), NOW) == "in 3h 5m"
    assert format_relative(NOW + timedelta(days=2, hours=4), NOW) == "in 2d 4h"


def test_format_relative_past():
    assert format_relative(NOW - timedelta(seconds=45), NOW) == "45s ago"
    assert format_relative(NOW - timedelta(minutes=12), NOW) == "12m ago"
    assert format_relative(NOW - timedelta(hours=3, minutes=5), NOW) == "3h 5m ago"
    assert format_relative(NOW - timedelta(days=2, hours=4), NOW) == "2d 4h ago"


def test_format_relative_boundaries():
    assert format_relative(NOW + timedelta(seconds=59), NOW) == "in 59s"
    assert format_relative(NOW + timedelta(seconds=60), NOW) == "in 1m"
    assert format_relative(NOW + timedelta(minutes=59), NOW) == "in 59m"
    assert format_relative(NOW + timedelta(hours=23, minutes=59), NOW) == "in 23h 59m"
    assert format_relative(NOW + timedelta(days=1, hours=0), NOW) == "in 1d 0h"
    assert format_relative(NOW + timedelta(hours=59, minutes=59), NOW) == "in 2d 11h"


def test_format_duration_none():
    assert format_duration(None) == "-"


def test_format_duration_short():
    assert format_duration(0.06) == "0.06s"
    assert format_duration(0.0) == "0.00s"
    assert format_duration(9.99) == "9.99s"


def test_format_duration_seconds():
    assert format_duration(10) == "10s"
    assert format_duration(42) == "42s"
    assert format_duration(59.9) == "59s"


def test_format_duration_minutes():
    assert format_duration(60) == "1m 0s"
    assert format_duration(182) == "3m 2s"
    assert format_duration(3599) == "59m 59s"


def test_format_duration_hours():
    assert format_duration(3600) == "1h 0m"
    assert format_duration(3840) == "1h 4m"
    assert format_duration(3600 * 4) == "4h 0m"


def test_row_cells_with_status():
    row = make_row(
        unit="demo.timer",
        next_=NOW + timedelta(seconds=45),
        last=NOW - timedelta(minutes=12),
        status=make_status(),
    )
    assert row_cells(row, NOW) == (
        "system",
        "demo.timer",
        "in 45s",
        "12m ago",
        "success",
        "0",
        "0.06s",
    )


def test_row_cells_without_status():
    row = make_row(unit="demo.timer", next_=None, last=None, status=None)
    assert row_cells(row, NOW) == (
        "system",
        "demo.timer",
        "-",
        "-",
        "-",
        "-",
        "-",
    )


def test_row_cells_empty_result_and_exit():
    row = make_row(status=make_status(result="", exit_status=None, duration_s=None))
    assert row_cells(row, NOW)[4:] == ("-", "-", "-")


def test_matches_filter_empty_matches_all():
    assert matches_filter(make_row(), "") is True


def test_matches_filter_unit():
    row = make_row(unit="systemd-tmpfiles-clean.timer", service="other.service")
    assert matches_filter(row, "tmpfiles")
    assert matches_filter(row, "TMPFILES")
    assert not matches_filter(row, "man-db")


def test_matches_filter_service():
    row = make_row(unit="x.timer", service="systemd-tmpfiles-clean.service")
    assert matches_filter(row, "tmpfiles")
    assert not matches_filter(row, "demo")


def test_matches_filter_description():
    row = make_row(
        unit="x.timer",
        service="y.service",
        status=make_status(description="Cleanup of Temporary Directories"),
    )
    assert matches_filter(row, "cleanup")
    assert matches_filter(row, "CLEANUP")
    assert not matches_filter(row, "tmpfiles")


def test_matches_filter_no_status_ignores_description():
    row = make_row(unit="x.timer", service="y.service", status=None)
    assert not matches_filter(row, "cleanup")
