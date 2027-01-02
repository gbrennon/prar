from __future__ import annotations

from collections.abc import Callable
from typing import cast

from textual.events import Key
from textual.screen import Screen

from pr_auto_reviewer.presentation.tui.components.conversation_tree import (
    ConversationTree,
)
from pr_auto_reviewer.presentation.tui.components.navigation import (
    NavigationButton,
    NavigationEventHandler,
    NavigationInput,
    NavigationMode,
    NavigationRichLog,
    NavigationSelect,
)
from pr_auto_reviewer.presentation.tui.containers.navigation import (
    NavigationOrientation,
)


class NavigationScreen(Screen[None]):
    """Screen base that updates every navigation-aware control as a group."""

    def navigation_action_for_key(self, key: str) -> Callable[[], None] | None:
        """Return a screen action for a key handled before focused inputs."""
        return None

    def __init__(
        self,
        navigation_mode: NavigationMode = NavigationMode.ARROWS,
        orientation: NavigationOrientation = NavigationOrientation.VERTICAL,
    ) -> None:
        super().__init__()
        self._navigation_mode = navigation_mode
        self.orientation = orientation

    def set_navigation_mode(self, mode: NavigationMode) -> None:
        """Apply a navigation mode to this screen and its child controls."""
        self._navigation_mode = mode
        for widget in self.query("*"):
            if isinstance(
                widget,
                (
                    NavigationInput,
                    NavigationSelect,
                    NavigationRichLog,
                    NavigationButton,
                    ConversationTree,
                ),
            ):
                widget.set_navigation_mode(mode)

    def handle_global_key(self, event: Key) -> bool:
        """Forward a global key to the owning application."""
        handler = cast(NavigationEventHandler, self.app)
        return handler.on_key(event)
