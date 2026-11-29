# timerdeck

A synthwave terminal dashboard for systemd timers and the services they trigger. timerdeck lists every timer in a single screen — unit, activated service, next and last run, last result, exit status, and duration — with a detail pane for the selected timer's service and a live tail of its journal. Start, stop, enable, disable, and run-a-service-now are all one key press away (with confirmation), and a filter/search keeps the table focused. A `--json` one-shot mode prints the same data for scripts and exits.

![timerdeck](docs/screenshot.svg)

## Features

- One screen listing every timer (user scope by default, system scope with `--system`, both with `--all`)
- Per-timer detail: service description, active/sub state, unit file state, result, exit status, and duration
- Live journal tail for the selected timer's service
- Start, stop, enable, disable, and run-now actions with a confirmation prompt
- Filter/search by unit name
- `--json` one-shot output for scripting
- Synthwave look: deep black background, cyan and electric-purple accents

## Requirements

- Linux
- systemd 252 or newer
- Python 3.11+

## Install

From the repository with pipx:

```sh
pipx install git+https://github.com/synthalorian/timerdeck
```

Or from a clone of the repository:

```sh
pipx install .
```

## Usage

Show the timer dashboard (user scope by default):

```sh
timerdeck
```

System scope:

```sh
timerdeck --system
```

Both user and system scope:

```sh
timerdeck --all
```

Print timers as JSON and exit (script-friendly):

```sh
timerdeck --json | jq '.[].timer'
```

### Keys

| Key      | Action             |
| -------- | ------------------ |
| `q`      | Quit               |
| `r`      | Reload             |
| `/`      | Filter             |
| `escape` | Clear filter       |
| `t`      | Run now (service)  |
| `s`      | Start timer        |
| `x`      | Stop timer         |
| `e`      | Enable timer       |
| `d`      | Disable timer      |

## JSON output

`timerdeck --json` prints a JSON array, one object per timer, sorted by next run (timers with no next run last):

```json
[
  {
    "scope": "user",
    "timer": "x.timer",
    "service": "x.service",
    "next": "2026-11-29T08:00:00+00:00",
    "last": "2026-11-28T08:00:00+00:00",
    "active_state": "inactive",
    "result": "success",
    "exit_status": 0,
    "duration_s": 0.06,
    "description": "..."
  }
]
```

Times are ISO 8601 in UTC, or `null` when there is none. Exit status is `null` when the unit has not run.

System-scope actions (start, stop, enable, disable) usually require root or polkit authorization.

## Development

```sh
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest
ruff check .
```

## License

MIT
