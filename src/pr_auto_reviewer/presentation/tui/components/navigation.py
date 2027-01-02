from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from textual.events import Key
from textual.widgets import Button, Input, RichLog, Select

from pr_auto_reviewer.presentation.tui.containers.navigation import (
    NavigationFocusTraversal,
    NavigationOrientation,
)


class NavigationEventHandler(Protocol):
    """Handle global navigation events for nested screens."""

    def on_key(self, event: Key) -> bool: ...

class NavigationMode(StrEnum):
    """Keyboard navigation modes supported by the dashboard inputs."""

    ARROWS = "arrows"
    VIM = "vim"
    EMACS = "emacs"

    @classmethod
    def parse(cls, value: str | None) -> NavigationMode:
        """Parse a configured mode, defaulting to conventional arrow keys."""
        normalized = (value or cls.ARROWS).strip().lower()
        try:
            return cls(normalized)
        except ValueError:
            return cls.ARROWS


class NavigationInput(Input):
    """Text input with explicit dashboard navigation semantics."""

    def __init__(
        self,
        *args: object,
        mode: NavigationMode = NavigationMode.ARROWS,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._navigation_mode = mode
        self._vim_insert_mode = False

    @property
    def navigation_mode(self) -> NavigationMode:
        """Return the active keyboard navigation mode."""
        return self._navigation_mode

    @property
    def is_vim_insert_mode(self) -> bool:
        """Return whether this input is currently accepting Vim text input."""
        return self._navigation_mode is NavigationMode.VIM and self._vim_insert_mode

    def set_navigation_mode(self, mode: NavigationMode) -> None:
        """Change the keyboard navigation mode and reset Vim insert state."""
        self._navigation_mode = mode
        self._vim_insert_mode = False

    async def _on_key(self, event: Key) -> None:
        if not self.is_vim_insert_mode and self._dispatch_screen_action(event):
            return
        if (
            not self.is_vim_insert_mode
            and self._is_global_navigation_key(event.key)
            and callable(getattr(self.screen, "handle_global_key", None))
            and self.screen.handle_global_key(event)
        ):
            return
        if self._navigation_mode is NavigationMode.ARROWS:
            await super()._on_key(event)
            return
        if self._navigation_mode is NavigationMode.EMACS:
            if event.key == "ctrl+b":
                self.action_cursor_left()
                self._consume(event)
                return
            if event.key == "ctrl+f":
                self.action_cursor_right()
                self._consume(event)
                return
            if event.key == "ctrl+n":
                NavigationFocusTraversal.move(
                    self, NavigationOrientation.VERTICAL, True
                )
                self._consume(event)
                return
            if event.key == "ctrl+p":
                NavigationFocusTraversal.move(
                    self, NavigationOrientation.VERTICAL, False
                )
                self._consume(event)
                return
            await super()._on_key(event)
            return
        if self._vim_insert_mode:
            if event.key == "escape":
                self._vim_insert_mode = False
                self._consume(event)
                return
            await super()._on_key(event)
            return
        if event.key == "i":
            self._vim_insert_mode = True
            self._consume(event)
            return
        if event.key in {"left", "right", "up", "down"}:
            self._consume(event)
            return
        if event.key == "h":
            self.action_cursor_left()
        elif event.key == "l":
            self.action_cursor_right()
        elif event.key == "j":
            NavigationFocusTraversal.move(self, NavigationOrientation.VERTICAL, True)
        elif event.key == "k":
            NavigationFocusTraversal.move(self, NavigationOrientation.VERTICAL, False)
        else:
            self._consume(event)
            return
        self._consume(event)

    def _dispatch_screen_action(self, event: Key) -> bool:
        screen = self.screen
        action_factory = getattr(screen, "navigation_action_for_key", None)
        action = action_factory(event.key) if action_factory is not None else None
        if action is None:
            return False
        action()
        self._consume(event)
        return True

    @staticmethod
    def _is_global_navigation_key(key: str) -> bool:
        """Return whether the application owns this normal-mode key."""
        return key in {
            "escape",
            "ctrl+q",
            "backspace",
            "q",
            "?",
            "question_mark",
            "ctrl+g",
            "ctrl+x",
            "ctrl+c",
        }

    @staticmethod
    def _consume(event: Key) -> None:
        event.stop()
        event.prevent_default()


class NavigationSelect(Select):
    """Select widget that participates in Vim and Emacs focus navigation."""

    def __init__(
        self,
        *args: object,
        mode: NavigationMode = NavigationMode.ARROWS,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._navigation_mode = mode

    @property
    def navigation_mode(self) -> NavigationMode:
        """Return the active keyboard navigation mode."""
        return self._navigation_mode

    def set_navigation_mode(self, mode: NavigationMode) -> None:
        """Change the keyboard navigation mode."""
        self._navigation_mode = mode

    async def _on_key(self, event: Key) -> None:
        movement = self._movement_for_key(event.key)
        if movement is not None:
            NavigationFocusTraversal.move(self, *movement)
            NavigationInput._consume(event)
            return
        await super()._on_key(event)

    def _movement_for_key(self, key: str) -> tuple[NavigationOrientation, bool] | None:
        if self._navigation_mode is NavigationMode.VIM:
            return {
                "h": (NavigationOrientation.HORIZONTAL, False),
                "l": (NavigationOrientation.HORIZONTAL, True),
                "j": (NavigationOrientation.VERTICAL, True),
                "k": (NavigationOrientation.VERTICAL, False),
            }.get(key)
        if self._navigation_mode is NavigationMode.EMACS:
            return {
                "left": (NavigationOrientation.HORIZONTAL, False),
                "right": (NavigationOrientation.HORIZONTAL, True),
                "up": (NavigationOrientation.VERTICAL, False),
                "down": (NavigationOrientation.VERTICAL, True),
                "ctrl+n": (NavigationOrientation.VERTICAL, True),
                "ctrl+p": (NavigationOrientation.VERTICAL, False),
            }.get(key)
        return None


class NavigationRichLog(RichLog):
    """Rich log with explicit keyboard scrolling for each navigation mode."""

    def __init__(
        self,
        *args: object,
        mode: NavigationMode = NavigationMode.ARROWS,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._navigation_mode = mode

    def set_navigation_mode(self, mode: NavigationMode) -> None:
        """Change the keyboard navigation mode."""
        self._navigation_mode = mode

    async def _on_key(self, event: Key) -> None:
        movement = self._movement_for_key(event.key)
        if movement is None:
            await super()._on_key(event)
            return
        self.scroll_relative(x=movement[0], y=movement[1], animate=False)
        NavigationInput._consume(event)

    def _movement_for_key(self, key: str) -> tuple[int, int] | None:
        if self._navigation_mode is NavigationMode.VIM:
            return {
                "h": (-1, 0),
                "l": (1, 0),
                "k": (0, -1),
                "j": (0, 1),
            }.get(key)
        if self._navigation_mode is NavigationMode.EMACS:
            return {
                "left": (-1, 0),
                "right": (1, 0),
                "up": (0, -1),
                "down": (0, 1),
                "ctrl+p": (0, -1),
                "ctrl+n": (0, 1),
            }.get(key)
        return None


class NavigationButton(Button):
    """Button that participates in Vim and Emacs focus navigation."""

    def __init__(
        self,
        *args: object,
        mode: NavigationMode = NavigationMode.ARROWS,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._navigation_mode = mode

    def set_navigation_mode(self, mode: NavigationMode) -> None:
        """Change the keyboard navigation mode."""
        self._navigation_mode = mode

    async def _on_key(self, event: Key) -> None:
        movement = self._movement_for_key(event.key)
        if movement is not None:
            NavigationFocusTraversal.move(self, *movement)
            NavigationInput._consume(event)
            return
        await super()._on_key(event)

    def _movement_for_key(self, key: str) -> tuple[NavigationOrientation, bool] | None:
        if self._navigation_mode is NavigationMode.VIM:
            return {
                "h": (NavigationOrientation.HORIZONTAL, False),
                "l": (NavigationOrientation.HORIZONTAL, True),
                "j": (NavigationOrientation.VERTICAL, True),
                "k": (NavigationOrientation.VERTICAL, False),
            }.get(key)
        if self._navigation_mode is NavigationMode.EMACS:
            return {
                "left": (NavigationOrientation.HORIZONTAL, False),
                "right": (NavigationOrientation.HORIZONTAL, True),
                "up": (NavigationOrientation.VERTICAL, False),
                "down": (NavigationOrientation.VERTICAL, True),
                "ctrl+n": (NavigationOrientation.VERTICAL, True),
                "ctrl+p": (NavigationOrientation.VERTICAL, False),
            }.get(key)
        return None


