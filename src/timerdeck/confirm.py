from __future__ import annotations

from typing import ClassVar

from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class ConfirmScreen(ModalScreen[bool]):
    """Modal screen that asks a yes/no question.

    Dismisses with `True` on "y" or the Yes button, `False` on "n", "escape"
    or the No button.
    """

    DEFAULT_CSS = """
    ConfirmScreen {
        layout: vertical;
        align: center middle;
    }
    #confirm-box {
        border: double $accent;
        padding: 2 4;
        layout: vertical;
        align: center middle;
    }
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("y", "confirm_yes", "Yes"),
        Binding("n", "confirm_no", "No"),
        Binding("escape", "confirm_no", "No"),
    ]

    def __init__(self, question: str) -> None:
        super().__init__()
        self.question = question

    def compose(self):
        question = Static(self.question, id="question")
        yes = Button("Yes", id="yes", action="screen.confirm_yes")
        no = Button("No", id="no", action="screen.confirm_no")
        return [Vertical(question, Horizontal(yes, no, id="confirm-buttons"), id="confirm-box")]

    def action_confirm_yes(self) -> None:
        self.dismiss(True)

    def action_confirm_no(self) -> None:
        self.dismiss(False)
