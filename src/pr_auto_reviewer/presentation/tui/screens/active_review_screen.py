from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Input, Static

from pr_auto_reviewer.application.dtos.responses.daemon_status_snapshot import (
    DaemonStatusSnapshot,
)
from pr_auto_reviewer.domain.value_objects.active_review_progress import (
    ActiveReviewProgress,
)
from pr_auto_reviewer.presentation.tui.components.active_review_display import (
    ActiveReviewDisplay,
)
from pr_auto_reviewer.presentation.tui.components.conversation_browser_port import (
    ConversationBrowserPort,
    ConversationFile,
    ConversationReview,
)
from pr_auto_reviewer.presentation.tui.components.conversation_content_view import (
    ConversationContentView,
)
from pr_auto_reviewer.presentation.tui.components.conversation_tree import (
    ConversationTree,
)
from pr_auto_reviewer.presentation.tui.components.key_hint_bar import KeyHintBar
from pr_auto_reviewer.presentation.tui.components.navigation import (
    NavigationInput,
    NavigationMode,
)
from pr_auto_reviewer.presentation.tui.screens.live_conversation_screen import (
    LiveConversationScreen,
)
from pr_auto_reviewer.presentation.tui.screens.snapshot_detail_screen import (
    SnapshotDetailScreen,
)


class ActiveReviewScreen(SnapshotDetailScreen):
    """Search, browse, and inspect persisted review conversations."""

    CSS = """
    Screen { layout: vertical; overflow-y: hidden; }
    #active-review { margin: 1; }
    #conversation-search { margin: 0 1; }
    #conversation-tree {
        margin: 0 1;
        height: 1fr;
        min-height: 8;
    }
    #conversation-path { margin: 0 1; color: $text-muted; }
    #conversation-view {
        margin: 1;
        padding: 1;
        height: 2fr;
        min-height: 8;
    }
    """
    BINDINGS: ClassVar[list[Binding]] = [
        Binding("w", "watch_live", "Watch live", priority=True),
        Binding("r", "refresh_browser", "Refresh", priority=True),
        Binding("escape", "back", "Back", priority=True),
    ]

    def __init__(
        self,
        status_provider: Callable[[], DaemonStatusSnapshot],
        navigation_mode: NavigationMode = NavigationMode.ARROWS,
        conversation_browser: ConversationBrowserPort | None = None,
    ) -> None:
        super().__init__(status_provider, navigation_mode)
        self._conversation_browser = conversation_browser
        self._active_review: ActiveReviewProgress | None = None
        self._reviews: tuple[ConversationReview, ...] = ()
        self._selected_review: ConversationReview | None = None
        self._selected_content = ""
        self._selected_label = ""
        self._collapsed_tree_nodes: set[tuple[str, ...]] = set()

    def compose(self) -> ComposeResult:
        yield Static("Review conversations", classes="detail-title")
        yield Static("No active review", id="active-review")
        yield NavigationInput(
            placeholder="Filter repository, PR, session, or conversation...",
            id="conversation-search",
            mode=self._navigation_mode,
        )
        yield ConversationTree(
            "Conversations",
            id="conversation-tree",
            mode=self._navigation_mode,
        )
        yield Static("No conversation selected", id="conversation-path")
        yield ConversationContentView(
            lambda: self._selected_content,
            id="conversation-view",
            live=False,
            mode=self._navigation_mode,
            markup=False,
            wrap=False,
        )
        yield Static("", id="error")
        yield KeyHintBar(
            self._navigation_mode,
            ConversationTree.key_hints(self._navigation_mode)
            + (("w", "Watch live"), ("r", "Refresh"), ("escape", "Back")),
        )

    def on_mount(self) -> None:
        super().on_mount()
        self._refresh_browser()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "conversation-search":
            self._refresh_browser()

    def on_tree_node_selected(self, event: ConversationTree.NodeSelected) -> None:
        data = event.node.data
        if not isinstance(data, tuple) or not data or data[0] != "file":
            return
        self._select_file(data[1], data[2], data[3])

    def on_tree_node_expanded(self, event: ConversationTree.NodeExpanded) -> None:
        key = self._tree_node_key(event.node)
        if key is not None:
            self._collapsed_tree_nodes.discard(key)

    def on_tree_node_collapsed(self, event: ConversationTree.NodeCollapsed) -> None:
        key = self._tree_node_key(event.node)
        if key is not None:
            self._collapsed_tree_nodes.add(key)

    def navigation_action_for_key(self, key: str) -> Callable[[], None] | None:
        if key == "w":
            return self.action_watch_live
        if key == "r":
            return self.action_refresh_browser
        return None

    def action_watch_live(self) -> None:
        """Open a content-only screen that follows the selected review live."""
        if self._selected_review is None or self._conversation_browser is None:
            return
        self.app.push_screen(
            LiveConversationScreen(
                self._conversation_browser,
                self._selected_review,
                self._navigation_mode,
            )
        )

    def action_refresh_browser(self) -> None:
        """Refresh the conversation tree and selected content."""
        self._refresh_browser()

    def _render_snapshot(self, snapshot: DaemonStatusSnapshot) -> None:
        review = snapshot.runtime_status.current_review if snapshot.runtime_status else None
        self._active_review = review
        if review is None:
            self.query_one("#active-review", Static).update("No active review")
            return
        self.query_one("#active-review", Static).update(
            ActiveReviewDisplay().details(review)
        )

    def _refresh_browser(self) -> None:
        if self._conversation_browser is None:
            return
        try:
            self._remember_tree_state()
            query = self.query_one("#conversation-search", Input).value.casefold().strip()
            self._reviews = tuple(
                review
                for review in self._conversation_browser.reviews()
                if self._matches_review(review, query)
            )
            if self._selected_review not in self._reviews:
                self._selected_review = self._reviews[0] if self._reviews else None
            self._render_tree()
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            self.query_one("#error", Static).update(str(error))

    def _remember_tree_state(self) -> None:
        tree = self.query_one("#conversation-tree", ConversationTree)
        for review_node in tree.root.children:
            self._remember_collapsed_node(review_node)
            for session_node in review_node.children:
                self._remember_collapsed_node(session_node)

    def _remember_collapsed_node(self, node: object) -> None:
        key = self._tree_node_key(node)
        if key is None:
            return
        if getattr(node, "is_expanded", False):
            self._collapsed_tree_nodes.discard(key)
        else:
            self._collapsed_tree_nodes.add(key)

    def _render_tree(self) -> None:
        tree = self.query_one("#conversation-tree", ConversationTree)
        tree.clear()
        tree.root.expand()
        if self._conversation_browser is None:
            tree.move_cursor(tree.root)
            return
        first_file: tuple[ConversationReview, str, ConversationFile] | None = None
        first_review_node = None
        for review in self._reviews:
            review_key = ("review", review.identifier)
            review_node = tree.root.add(
                self._review_label(review),
                data=("review", review),
                expand=review_key not in self._collapsed_tree_nodes,
            )
            if first_review_node is None:
                first_review_node = review_node
            for session in self._conversation_browser.sessions(review):
                session_key = ("session", review.identifier, session)
                session_node = review_node.add(
                    self._session_label(session),
                    data=("session", review, session),
                    expand=session_key not in self._collapsed_tree_nodes,
                )
                for file in self._conversation_browser.files(review, session):
                    if first_file is None:
                        first_file = (review, session, file)
                    session_node.add_leaf(
                        self._file_label(file),
                        data=("file", review, session, file),
                    )
        tree.call_after_refresh(lambda: tree.move_cursor(first_review_node or tree.root))
        if self._selected_content == "" and first_file is not None:
            self._select_file(*first_file)

    def _select_file(
        self,
        review: ConversationReview,
        session: str,
        file: ConversationFile,
    ) -> None:
        if self._conversation_browser is None:
            return
        try:
            self._selected_review = review
            self._selected_label = self._file_label(file)
            self._selected_content = self._conversation_browser.read(file.path)
            self.query_one("#conversation-path", Static).update(
                f"Reading: {self._selected_label}"
            )
            self.query_one("#conversation-view", ConversationContentView).show_content(
                self._selected_content or "(empty conversation)"
            )
            self.query_one("#error", Static).update("")
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            self.query_one("#error", Static).update(str(error))

    def _matches_review(self, review: ConversationReview, query: str) -> bool:
        if not query:
            return True
        if query in self._review_label(review).casefold():
            return True
        if self._conversation_browser is None:
            return False
        for session in self._conversation_browser.sessions(review):
            if query in self._session_label(session).casefold():
                return True
            if any(
                query in self._file_label(file).casefold()
                for file in self._conversation_browser.files(review, session)
            ):
                return True
        return False

    def _review_label(self, review: ConversationReview) -> str:
        identifier = review.identifier
        parts = identifier.rsplit("_", 1)
        repository = parts[0].replace("_", "/") if len(parts) == 2 else identifier
        pull_request = f" #{parts[1]}" if len(parts) == 2 and parts[1].isdigit() else ""
        return f"{repository}{pull_request} · {self._timestamp(review.modified_at)}"

    def _session_label(self, session: str) -> str:
        return f"Session · {self._timestamp(self._session_timestamp(session))}"

    def _file_label(self, file: ConversationFile) -> str:
        name = Path(file.name).stem
        phase = name.split("-", 1)[-1].replace("-", " ").title()
        return f"{phase} · {file.name} · {self._timestamp(file.modified_at)}"

    def _tree_node_key(self, node: object) -> tuple[str, ...] | None:
        data = getattr(node, "data", None)
        if not isinstance(data, tuple) or not data:
            return None
        if data[0] == "review" and len(data) == 2:
            review = data[1]
            if isinstance(review, ConversationReview):
                return ("review", review.identifier)
        if data[0] == "session" and len(data) == 3:
            review, session = data[1:]
            if isinstance(review, ConversationReview) and isinstance(session, str):
                return ("session", review.identifier, session)
        return None

    def _session_timestamp(self, session: str) -> float:
        try:
            return datetime.strptime(session, "%Y%m%d_%H%M%S").timestamp()
        except ValueError:
            return 0.0

    def _timestamp(self, value: float) -> str:
        if value <= 0:
            return "time unavailable"
        return datetime.fromtimestamp(value).strftime("%b %d, %H:%M")
