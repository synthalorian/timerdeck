# timerdeck: spec

A terminal dashboard for systemd timers and the services they trigger.

## Goals
- One screen that lists every timer (user scope by default, system scope with `--system`, both with `--all`)
  with: unit, activated service, next run, last run, last result, last exit status, last run duration.
- A detail pane for the selected timer's service (description, states, unit file state) and a live tail of its journal.
- Keys to start, stop, enable, disable a unit and trigger a service now. Every action asks for confirmation first.
- Filter/search by unit name.
- `--json` one-shot mode that prints the same data for scripts and exits.
- Synthwave look: background `#101014`, primary cyan `#00f0ff`, accent electric purple `#b57bff`.

## Non-goals
- Editing unit files, creating timers, remote hosts.

## Platform
Linux with systemd 252 or newer. Python 3.11+. Runtime dependency: `textual`. Tests use `pytest` and never call
the real `systemctl`/`journalctl` for anything but read-only listing; all actions are mocked.

## Data sources
| Data | Command |
| --- | --- |
| Timers | `systemctl [--user] list-timers --all --output=json` (fields `unit`, `activates`, `next`, `last` in microseconds since the epoch; `0` or `null` means none; `left`/`passed` are ignored) |
| Unit status | `systemctl [--user] show UNIT -p Id,Description,LoadState,ActiveState,SubState,UnitFileState,Result,ExecMainStatus,ExecMainCode,ExecMainStartTimestamp,ExecMainExitTimestamp,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic` (`KEY=VALUE` lines) |
| Journal | `journalctl [--user] -u UNIT -o json -n N --no-pager` (one JSON object per line; `MESSAGE` may be a list of byte values) |
| Actions | `systemctl [--user] start/stop/enable/disable UNIT` |

## Package layout
```
src/timerdeck/__init__.py      version
src/timerdeck/model.py         dataclasses
src/timerdeck/parse.py         pure parsers (no subprocess)
src/timerdeck/systemd.py       command runner with an injectable runner function, collect()
src/timerdeck/cli.py           argument parsing, --json, launches the app
src/timerdeck/app.py           Textual app
src/timerdeck/theme.py         colors and CSS
tests/                         pytest, fixtures in tests/fixtures captured from a real machine
```

## JSON output (`--json`)
A JSON array, one object per timer, sorted by next run (timers with no next run last):
```json
{"scope": "user", "timer": "x.timer", "service": "x.service",
 "next": "2026-11-29T08:00:00+00:00", "last": "2026-11-28T08:00:00+00:00",
 "active_state": "inactive", "result": "success", "exit_status": 0, "duration_s": 0.06,
 "description": "..."}
```
Times are ISO 8601 in UTC, or `null`. Exit code 0 on success, 1 if systemctl fails.
