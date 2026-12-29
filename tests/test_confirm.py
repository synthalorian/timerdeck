from __future__ import annotations

import pytest
from textual.app import App

from timerdeck.confirm import ConfirmScreen


class ConfirmApp(App[None]):
    def __init__(self) -> None:
        super().__init__()
        self.results: list[bool] = []

    def on_mount(self) -> None:
        self.push_screen(ConfirmScreen("Continue?"), callback=self.results.append)


@pytest.mark.asyncio
@pytest.mark.parametrize(("button_id", "expected"), [("yes", True), ("no", False)])
async def test_confirm_button_dismisses_with_result(button_id: str, expected: bool):
    app = ConfirmApp()
    async with app.run_test() as pilot:
        await pilot.click(f"#{button_id}")
        await pilot.pause()
        assert app.results == [expected]
