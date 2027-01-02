from __future__ import annotations

from collections.abc import Callable

from pr_auto_reviewer.presentation.tui.components.navigation import (
    NavigationMode,
    NavigationRichLog,
)


class ConversationContentView(NavigationRichLog):
    """Render static or live text content in the available screen area."""

    CSS = """
    ConversationContentView {
        width: 1fr;
        height: 1fr;
        min-width: 0;
        min-height: 0;
    }
    """

    def __init__(
        self,
        content_provider: Callable[[], str],
        *,
        live: bool = False,
        mode: NavigationMode = NavigationMode.ARROWS,
        **kwargs: object,
    ) -> None:
        super().__init__(mode=mode, **kwargs)
        self._content_provider = content_provider
        self._live = live
        self._last_content = ""
        self._error: str | None = None

    @property
    def live(self) -> bool:
        """Return whether this view refreshes content continuously."""
        return self._live

    def on_mount(self) -> None:
        """Load content and schedule refreshes for live views."""
        self.refresh_content()
        if self._live:
            self.set_interval(1.0, self.refresh_content)

    @property
    def error(self) -> str | None:
        """Return the latest provider error, if one occurred."""
        return self._error

    def refresh_content(self) -> None:
        """Read and render the current content from the provider."""
        try:
            self.show_content(self._content_provider() or "(empty conversation)")
            self._error = None
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            self._error = str(error)
            self._last_content = ""
            self.clear()
            self._write_content("Content unavailable")

    def show_content(self, content: str) -> None:
        """Render supplied content while preserving live append behavior."""
        if self._live and self._last_content and content.startswith(self._last_content):
            appended = content[len(self._last_content):]
            if appended:
                self._write_content(appended)
        else:
            self.clear()
            self._write_content(content)
        self._last_content = content

    def _write_content(self, content: str) -> None:
        lines = content.splitlines() or [content]
        width = max(self.size.width, *(len(line) for line in lines))
        self.write(content, width=width)
