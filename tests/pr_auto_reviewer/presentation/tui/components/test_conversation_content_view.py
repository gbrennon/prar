from collections.abc import Callable

import pytest
from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import Static

from pr_auto_reviewer.presentation.tui.components.conversation_content_view import (
    ConversationContentView,
)
from pr_auto_reviewer.presentation.tui.components.navigation import NavigationMode


class ContentApp(App[None]):
    def __init__(self, provider: Callable[[], str], live: bool) -> None:
        super().__init__()
        self._view = ConversationContentView(
            provider,
            live=live,
            mode=NavigationMode.VIM,
        )

    def compose(self) -> ComposeResult:
        yield Static("root", id="root")

    def on_mount(self) -> None:
        self.push_screen(ContentScreen(self._view))


class ContentScreen(Screen[None]):
    def __init__(self, view: ConversationContentView) -> None:
        super().__init__()
        self._view = view

    def compose(self) -> ComposeResult:
        yield self._view


@pytest.mark.asyncio
async def test_static_content_view_loads_once_and_fills_available_space() -> None:
    content = ["first conversation"]
    app = ContentApp(lambda: content[0], live=False)

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        view = pilot.app.screen_stack[-1].query_one(ConversationContentView)
        assert "first conversation" in view.render_line(0).text
        assert view.size.width == 80
        assert view.size.height == 24
        content[0] = "second conversation"
        await pilot.pause(1.1)
        assert "first conversation" in view.render_line(0).text


@pytest.mark.asyncio
async def test_live_content_view_appends_new_content_in_real_time() -> None:
    content = ["first conversation"]
    app = ContentApp(lambda: content[0], live=True)

    async with app.run_test() as pilot:
        await pilot.pause()
        view = pilot.app.screen_stack[-1].query_one(ConversationContentView)
        content[0] = "first conversation\nsecond conversation"
        await pilot.pause(1.1)
        rendered = "\n".join(view.render_line(i).text for i in range(4))
        assert "first conversation" in rendered
        assert "second conversation" in rendered
