from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import ClassVar

from rich.text import Text
from textual.app import App
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Header, Input, RichLog, Static

from .confirm import ConfirmScreen
from .format import format_duration, matches_filter, row_cells
from .model import JournalEntry, TimerRow
from .systemd import Systemd, SystemdError
from .theme import APP_CSS, ERROR, OK

_COLUMNS = ("Scope", "Timer", "Next", "Last", "Result", "Exit", "Duration")
_RESULT_INDEX = 4


def _row_key(row: TimerRow) -> str:
    return f"{row.timer.scope}:{row.timer.unit}"


def _shorten_scope(scope: str) -> str:
    """Shorten the scope for display so all table columns fit at narrow widths."""
    return "sys" if scope == "system" else scope


class TimerDeckApp(App):
    """Terminal dashboard for systemd timers and the services they activate."""

    TITLE = "timerdeck"

    CSS = APP_CSS

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("q", "quit", "Quit"),
        Binding("r", "reload", "Reload"),
        Binding("/", "filter", "Filter"),
        Binding("escape", "clear_filter", "Clear filter"),
        Binding("t", "run_now", "Run now (service)"),
        Binding("s", "start", "Start timer"),
        Binding("x", "stop", "Stop timer"),
        Binding("e", "enable", "Enable timer"),
        Binding("d", "disable", "Disable timer"),
    ]

    def __init__(
        self,
        scopes: list[str],
        systemd: Systemd,
        refresh_seconds: float = 5.0,
        journal_seconds: float = 2.0,
        journal_lines: int = 100,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        super().__init__()
        self.sub_title = " + ".join(scopes)
        self.scopes = scopes
        self.systemd = systemd
        self.refresh_seconds = refresh_seconds
        self.journal_seconds = journal_seconds
        self.journal_lines = journal_lines
        self.now = now if now is not None else (lambda: datetime.now(UTC))
        self.rows: list[TimerRow] = []
        self._current_row_key: str | None = None
        self._last_journal_time: datetime | None = None

    def compose(self):
        self.table = DataTable(id="timers", cursor_type="row", zebra_stripes=True)
        # Tight padding so all seven columns fit at typical terminal widths.
        self.table.cell_padding = 0
        self.table.border_title = "timers"
        self.filter_input = Input(
            id="filter",
            placeholder="filter timers...",
            classes="hidden",
        )
        self.detail = Static(id="detail")
        self.detail.border_title = "unit"
        self.journal = RichLog(id="journal", wrap=True, markup=False, max_lines=1000)
        self.journal.border_title = "journal"
        return [
            Header(),
            self.filter_input,
            Horizontal(self.table, Vertical(self.detail, self.journal, id="right")),
            Footer(),
        ]

    def on_mount(self) -> None:
        for label in _COLUMNS:
            self.table.add_column(label)
        self.reload()
        self.table.focus()
        self.set_interval(self.refresh_seconds, self.reload, name="refresh")
        self.set_interval(self.journal_seconds, self.poll_journal, name="poll-journal")

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        self._current_row_key = event.row_key.value
        row = self._row_by_key(self._current_row_key) if self._current_row_key else None
        if row is None:
            return
        self._show_detail(row)
        self._show_journal(row)

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.control is not self.filter_input:
            return
        self._apply_filter()

    def action_reload(self) -> None:
        self.reload()

    def action_filter(self) -> None:
        self.filter_input.remove_class("hidden")
        self.filter_input.focus()

    def action_clear_filter(self) -> None:
        self.filter_input.clear()
        self.filter_input.add_class("hidden")
        self.table.focus()

    def _current_row(self) -> TimerRow | None:
        if self._current_row_key is None:
            return None
        return self._row_by_key(self._current_row_key)

    def action_run_now(self) -> None:
        row = self._current_row()
        if row is None or not row.timer.activates:
            return
        self._confirm_action("start", row.timer.activates, row.timer.scope)

    def action_start(self) -> None:
        row = self._current_row()
        if row is None:
            return
        self._confirm_action("start", row.timer.unit, row.timer.scope)

    def action_stop(self) -> None:
        row = self._current_row()
        if row is None:
            return
        self._confirm_action("stop", row.timer.unit, row.timer.scope)

    def action_enable(self) -> None:
        row = self._current_row()
        if row is None:
            return
        self._confirm_action("enable", row.timer.unit, row.timer.scope)

    def action_disable(self) -> None:
        row = self._current_row()
        if row is None:
            return
        self._confirm_action("disable", row.timer.unit, row.timer.scope)

    def _confirm_action(self, verb: str, unit: str, scope: str) -> None:
        self.push_screen(
            ConfirmScreen(f"{verb} {unit} ({scope})?"),
            callback=lambda result: self._on_action_result(result, verb, unit, scope),
        )

    def _on_action_result(self, result: bool, verb: str, unit: str, scope: str) -> None:
        if not result:
            return
        try:
            self.systemd.action(verb, unit, scope)
        except SystemdError as exc:
            self.notify(str(exc), severity="error", title=f"{verb} {unit} failed")
            return
        self.notify(f"{verb} {unit}: ok")
        self.reload()

    def reload(self) -> None:
        try:
            self.rows = self.systemd.collect(self.scopes)
        except SystemdError as exc:
            self._set_detail(str(exc))
            return
        self._fill_table()

    def _set_detail(self, text: str) -> None:
        """Set the detail pane text so the Static re-renders on screen."""
        self.detail.update(text)

    def _fill_table(self) -> None:
        current_key = self._current_row_key
        self.table.clear()
        now = self.now()
        filter_text = self.filter_input.value
        for row in self.rows:
            if matches_filter(row, filter_text):
                cells = list(row_cells(row, now))
                cells[0] = _shorten_scope(cells[0])
                self._color_result_cell(cells)
                self.table.add_row(*cells, key=_row_key(row))
        self._restore_cursor(current_key)

    def _color_result_cell(self, cells: list[str]) -> None:
        """Color the Result cell: success in OK, other results in ERROR.

        Empty results stay plain so `format.row_cells` keeps returning strings."""
        result = cells[_RESULT_INDEX]
        if result == "-":
            return
        style = OK if result == "success" else ERROR
        cells[_RESULT_INDEX] = Text(result, style=f"color {style}")

    def _apply_filter(self) -> None:
        self._fill_table()

    def _restore_cursor(self, row_key: str | None) -> None:
        if row_key is None:
            return
        for index, row in enumerate(self.table.ordered_rows):
            if row.key.value == row_key:
                self.table.move_cursor(row=index)
                return

    def _row_by_key(self, row_key: str) -> TimerRow | None:
        for row in self.rows:
            if _row_key(row) == row_key:
                return row
        return None

    def _show_detail(self, row: TimerRow) -> None:
        status = row.status
        if status is None:
            self._set_detail("No status available for this unit.")
            return
        lines = [
            status.id,
            status.description,
            f"active: {status.active_state}",
            f"sub: {status.sub_state}",
            f"unit file: {status.unit_file_state}",
            f"result: {status.result}",
            f"exit: {status.exit_status}",
        ]
        if status.started is not None:
            lines.append(f"started: {status.started.astimezone():%Y-%m-%d %H:%M:%S}")
        if status.exited is not None:
            lines.append(f"exited: {status.exited.astimezone():%Y-%m-%d %H:%M:%S}")
        if status.duration_s is not None:
            lines.append(f"duration: {format_duration(status.duration_s)}")
        self._set_detail("\n".join(lines))

    def _show_journal(self, row: TimerRow) -> None:
        service = row.timer.activates
        self.journal.clear()
        self._last_journal_time = None
        if not service:
            return
        try:
            entries = self.systemd.journal(service, row.timer.scope, self.journal_lines)
        except SystemdError:
            return
        for entry in entries:
            self.journal.write(self._format_journal_line(entry))
        if entries:
            self._last_journal_time = entries[-1].time

    def _format_journal_line(self, entry: JournalEntry) -> str:
        time = entry.time.astimezone().strftime("%H:%M:%S")
        identifier = entry.identifier or "unknown"
        pid = f"[{entry.pid}]" if entry.pid is not None else ""
        return f"{time} {identifier}{pid}: {entry.message}"

    def poll_journal(self) -> None:
        if self._current_row_key is None:
            return
        row = self._row_by_key(self._current_row_key)
        if row is None:
            return
        service = row.timer.activates
        if not service:
            return
        try:
            entries = self.systemd.journal(service, row.timer.scope, self.journal_lines)
        except SystemdError:
            return
        last_time = self._last_journal_time
        for entry in entries:
            if last_time is None or entry.time > last_time:
                self.journal.write(self._format_journal_line(entry))
                last_time = entry.time
        self._last_journal_time = last_time


def run_app(scopes: list[str], systemd: Systemd) -> int:
    """Run the Textual dashboard and return 0 on clean exit."""
    app = TimerDeckApp(scopes, systemd)
    app.run()
    return 0
