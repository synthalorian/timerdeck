from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from timerdeck.model import Timer, TimerRow, UnitStatus
from timerdeck.parse import (
    parse_journal,
    parse_list_timers,
    parse_show,
    parse_unit_status,
    usec_to_datetime,
)

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_usec_to_datetime_edges():
    assert usec_to_datetime(None) is None
    assert usec_to_datetime(0) is None
    assert usec_to_datetime(-1) is None
    assert usec_to_datetime(1_000_000) == datetime(1970, 1, 1, 0, 0, 1, tzinfo=UTC)
    assert usec_to_datetime(1795940793736894) == datetime(
        2026, 11, 29, 8, 26, 33, 736894, tzinfo=UTC
    )


def test_usec_to_datetime_rejects_infinite_timestamp():
    assert usec_to_datetime(2**64 - 1) is None


@pytest.mark.parametrize("value", [False, True, 1.5, "1000000"])
def test_usec_to_datetime_rejects_non_integer_timestamps(value):
    assert usec_to_datetime(value) is None


def test_parse_list_timers_system():
    timers = parse_list_timers(fixture_text("system-list-timers.json"), "system")
    assert len(timers) == 6
    assert timers[0].unit == "man-db.timer"
    assert timers[0].activates == "man-db.service"
    assert timers[0].scope == "system"
    assert timers[0].next == datetime(2026, 11, 29, 8, 26, 33, 736894, tzinfo=UTC)
    assert timers[0].last == datetime(2026, 11, 28, 5, 38, 44, 559475, tzinfo=UTC)
    for timer in timers:
        assert timer.next is not None and timer.next.tzinfo is not None
        assert timer.last is not None and timer.last.tzinfo is not None
        assert timer.next.utcoffset() is not None


def test_parse_list_timers_user():
    timers = parse_list_timers(fixture_text("user-list-timers.json"), "user")
    assert len(timers) == 1
    assert timers[0].unit == "queue-worker.timer"
    assert timers[0].activates == "queue-worker.service"
    assert timers[0].scope == "user"
    assert timers[0].next == datetime(2026, 11, 29, 7, 55, 17, 868452, tzinfo=UTC)
    assert timers[0].last == datetime(2026, 11, 29, 7, 54, 17, 809063, tzinfo=UTC)


def test_parse_list_timers_never_run():
    timers = parse_list_timers(fixture_text("never-run-list-timers.json"), "system")
    assert len(timers) == 1
    assert timers[0].unit == "backup-sync.timer"
    assert timers[0].next is None
    assert timers[0].last is None


@pytest.mark.parametrize("text", ["not json", "{}", '"timer"', "null"])
def test_parse_list_timers_rejects_invalid_top_level_payloads(text: str):
    assert parse_list_timers(text, "user") == []


def test_parse_list_timers_skips_non_object_entries():
    text = """[
        null,
        42,
        ["unit", "activates"],
        {"unit": "valid.timer", "activates": "valid.service", "next": 1000000}
    ]"""
    assert parse_list_timers(text, "system") == [
        Timer(
            scope="system",
            unit="valid.timer",
            activates="valid.service",
            next=datetime(1970, 1, 1, 0, 0, 1, tzinfo=UTC),
            last=None,
        )
    ]


@pytest.mark.parametrize(
    "name",
    [
        "show-failed.service.txt",
        "show-man-db.service.txt",
        "show-tmpfiles-clean.service.txt",
        "show-tmpfiles-clean.timer.txt",
        "show-user-queue-worker.service.txt",
    ],
)
def test_parse_show_fixtures(name: str):
    props = parse_show(fixture_text(name))
    assert "Id" in props
    assert props["Description"]
    if name.endswith(".service.txt"):
        assert props["Triggers"] == ""


def test_parse_show_splits_on_first_equals():
    props = parse_show("A=B=C\n\n  X= \nnoequalsline\n")
    assert props == {"A": "B=C", "X": ""}


def test_parse_unit_status_failed():
    props = parse_show(fixture_text("show-failed.service.txt"))
    status = parse_unit_status(props)
    assert status.id == "backup-sync.service"
    assert status.result == "exit-code"
    assert status.exit_status == 2
    assert status.duration_s == 7.25
    assert status.started is not None
    assert status.exited is not None
    assert (
        status.started.year,
        status.started.month,
        status.started.day,
        status.started.hour,
        status.started.minute,
        status.started.second,
    ) == (2026, 11, 28, 3, 0, 0)
    assert (
        status.exited.year,
        status.exited.month,
        status.exited.day,
        status.exited.hour,
        status.exited.minute,
        status.exited.second,
    ) == (2026, 11, 28, 3, 0, 7)


def test_parse_unit_status_tmpfiles_clean():
    props = parse_show(fixture_text("show-tmpfiles-clean.service.txt"))
    status = parse_unit_status(props)
    assert status.exit_status == 0
    assert status.result == "success"
    assert status.duration_s is not None
    assert 0 < status.duration_s < 1
    assert status.duration_s == 0.028


def test_parse_unit_status_man_db():
    props = parse_show(fixture_text("show-man-db.service.txt"))
    status = parse_unit_status(props)
    assert status.exit_status == 0
    assert status.duration_s == 0.947


def test_parse_unit_status_queue_worker():
    props = parse_show(fixture_text("show-user-queue-worker.service.txt"))
    status = parse_unit_status(props)
    assert status.exit_status == 0
    assert status.duration_s == 0.058


def test_parse_unit_status_timer():
    props = parse_show(fixture_text("show-tmpfiles-clean.timer.txt"))
    status = parse_unit_status(props)
    assert status.exit_status is None
    assert status.duration_s is None
    assert status.started is None
    assert status.exited is None
    assert status.active_state == "active"
    assert status.sub_state == "waiting"


def test_parse_unit_status_ignores_invalid_execution_values():
    status = parse_unit_status(
        {
            "ExecMainCode": "exited",
            "ExecMainStatus": "not-an-integer",
            "ExecMainStartTimestampMonotonic": "2000000",
            "ExecMainExitTimestampMonotonic": "1000000",
        }
    )
    assert status.exit_status is None
    assert status.duration_s is None


def test_parse_journal():
    entries = parse_journal(fixture_text("journal-tmpfiles-clean.jsonl"))
    assert len(entries) == 7
    assert entries[0].time == datetime(2026, 11, 27, 20, 44, 15, 572972, tzinfo=UTC)
    assert entries[0].priority == 6
    assert entries[0].identifier == "systemd"
    assert entries[0].pid == 1
    assert entries[0].message == "Starting Cleanup of Temporary Directories..."
    last = entries[-1]
    assert last.message == "hi\ufffd"
    assert last.priority == 3
    assert last.pid == 42
    assert last.identifier == "demo"
    for entry in entries:
        assert entry.time.tzinfo is not None


def test_parse_journal_skips_blank_and_garbage():
    text = fixture_text("journal-tmpfiles-clean.jsonl")
    entries = parse_journal(text + "\n\n   \nnot json at all\n[1, 2, 3]\n")
    assert len(entries) == 7
    assert entries[-1].message == "hi\ufffd"


def test_parse_journal_skips_invalid_timestamps_and_defaults_optional_fields():
    text = """{"__REALTIME_TIMESTAMP": true, "MESSAGE": "boolean timestamp"}
{"__REALTIME_TIMESTAMP": "invalid", "MESSAGE": "invalid timestamp"}
{"MESSAGE": "missing timestamp"}
{"__REALTIME_TIMESTAMP": "1000000", "PRIORITY": "invalid", "_PID": false, "MESSAGE": 7}
"""
    entries = parse_journal(text)
    assert len(entries) == 1
    assert entries[0].time == datetime(1970, 1, 1, 0, 0, 1, tzinfo=UTC)
    assert entries[0].priority == 6
    assert entries[0].identifier == ""
    assert entries[0].pid is None
    assert entries[0].message == ""


def test_timer_row_to_dict():
    timer = Timer(
        scope="user",
        unit="queue-worker.timer",
        activates="queue-worker.service",
        next=datetime(2026, 11, 29, 7, 55, 17, 868452, tzinfo=UTC),
        last=datetime(2026, 11, 29, 7, 54, 17, 809063, tzinfo=UTC),
    )
    status = UnitStatus(
        id="queue-worker.service",
        description="Queue worker (one job)",
        load_state="loaded",
        active_state="inactive",
        sub_state="dead",
        unit_file_state="disabled",
        result="success",
        exit_status=0,
        started=datetime(2026, 11, 29, 2, 54, 17),
        exited=datetime(2026, 11, 29, 2, 54, 17),
        duration_s=0.058,
    )
    row = TimerRow(timer=timer, status=status)
    assert row.to_dict() == {
        "scope": "user",
        "timer": "queue-worker.timer",
        "service": "queue-worker.service",
        "next": "2026-11-29T07:55:17.868452+00:00",
        "last": "2026-11-29T07:54:17.809063+00:00",
        "active_state": "inactive",
        "result": "success",
        "exit_status": 0,
        "duration_s": 0.058,
        "description": "Queue worker (one job)",
    }


def test_timer_row_to_dict_without_status():
    timer = Timer(
        scope="system",
        unit="backup-sync.timer",
        activates="backup-sync.service",
        next=None,
        last=None,
    )
    row = TimerRow(timer=timer, status=None)
    d = row.to_dict()
    assert d["scope"] == "system"
    assert d["timer"] == "backup-sync.timer"
    assert d["service"] == "backup-sync.service"
    assert d["next"] is None
    assert d["last"] is None
    assert d["active_state"] is None
    assert d["result"] is None
    assert d["exit_status"] is None
    assert d["duration_s"] is None
    assert d["description"] is None
