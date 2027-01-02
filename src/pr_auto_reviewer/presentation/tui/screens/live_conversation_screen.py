from __future__ import annotations

from textual.app import ComposeResult

from pr_auto_reviewer.presentation.tui.components.conversation_browser_port import (
    ConversationBrowserPort,
    ConversationReview,
)
from pr_auto_reviewer.presentation.tui.components.conversation_content_view import (
    ConversationContentView,
)
from pr_auto_reviewer.presentation.tui.components.navigation import NavigationMode
from pr_auto_reviewer.presentation.tui.screens.navigation_screen import NavigationScreen


class LiveConversationScreen(NavigationScreen):
    """Show only the selected review's latest conversation in real time."""

    CSS = """
    Screen { layout: vertical; overflow: hidden; }
    ConversationContentView { margin: 0; padding: 1; }
    """

    def __init__(
        self,
        conversation_browser: ConversationBrowserPort,
        review: ConversationReview,
        navigation_mode: NavigationMode = NavigationMode.ARROWS,
    ) -> None:
        super().__init__(navigation_mode)
        self._conversation_browser = conversation_browser
        self._review = review

    def compose(self) -> ComposeResult:
        yield ConversationContentView(
            self._read_latest,
            live=True,
            mode=self._navigation_mode,
        )

    def _read_latest(self) -> str:
        file = self._conversation_browser.latest_live_file(self._review)
        return "" if file is None else self._conversation_browser.read(file.path)
