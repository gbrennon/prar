from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from textual.app import App, ComposeResult
from textual.events import Key
from textual.widgets import Input, Static, Tree

from pr_auto_reviewer.application.dtos.responses.daemon_status_snapshot import (
    DaemonStatusSnapshot,
)
from pr_auto_reviewer.domain.value_objects.active_review_progress import (
    ActiveReviewProgress,
)
from pr_auto_reviewer.domain.value_objects.daemon_runtime_status import (
    DaemonRuntimeStatus,
)
from pr_auto_reviewer.domain.value_objects.daemon_state import DaemonState
from pr_auto_reviewer.presentation.tui.components.conversation_browser_port import (
    ConversationFile,
    ConversationReview,
)
from pr_auto_reviewer.presentation.tui.components.conversation_content_view import (
    ConversationContentView,
)
from pr_auto_reviewer.presentation.tui.components.conversation_tree import (
    ConversationTree,
)
from pr_auto_reviewer.presentation.tui.components.navigation import (
    NavigationMode,
    NavigationRichLog,
)
from pr_auto_reviewer.presentation.tui.screens.active_review_screen import (
    ActiveReviewScreen,
)


class FakeConversationBrowser:
    def __init__(self) -> None:
        self.review = ConversationReview("owner_repo_42", Path("/transcripts/owner_repo_42"))
        self.first = ConversationFile("01-reviewer.md", self.review.path / "session-a" / "01-reviewer.md")
        self.second = ConversationFile("02-verifier.md", self.review.path / "session-a" / "02-verifier.md")
        self.contents = {self.first.path: "review line", self.second.path: "verifier line"}
        self.live_file = self.first

    def reviews(self) -> tuple[ConversationReview, ...]:
        return (self.review,)

    def sessions(self, review: ConversationReview) -> tuple[str, ...]:
        return ("session-a",)

    def files(self, review: ConversationReview, session: str) -> tuple[ConversationFile, ...]:
        return (self.first, self.second)

    def read(self, path: Path) -> str:
        return self.contents[path]

    def latest_live_file(self, review: ConversationReview) -> ConversationFile:
        return self.live_file


class MissingDirectoryConversationBrowser(FakeConversationBrowser):
    def sessions(self, review: ConversationReview) -> tuple[str, ...]:
        raise FileNotFoundError(review.path)


class ReviewApp(App[None]):
    def __init__(self, screen: ActiveReviewScreen) -> None:
        super().__init__()
        self._screen = screen

    def compose(self) -> ComposeResult:
        yield Static("root", id="root")

    def on_mount(self) -> None:
        self.push_screen(self._screen)

    def on_key(self, event: Key) -> None:
        focused = self.screen.focused
        if isinstance(focused, ConversationTree) and focused.handle_navigation_key(event.key):
            event.stop()
            event.prevent_default()


class TestActiveReviewScreen:
    @pytest.fixture
    def snapshot(self) -> DaemonStatusSnapshot:
        review = ActiveReviewProgress("owner/repo", 42, "Title", "abc123", "now")
        runtime = DaemonRuntimeStatus(
            pid=1,
            daemon_mode=True,
            state=DaemonState.REVIEWING,
            updated_at="now",
            poll_interval_seconds=60,
            allowed_repositories=(),
            current_cycle=1,
            current_review=review,
        )
        return DaemonStatusSnapshot(runtime, True, (), ())

    @pytest.mark.asyncio
    async def test_search_matches_conversation_filename(self, snapshot: DaemonStatusSnapshot) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.click("#conversation-search")
            await pilot.press("0", "2", "-", "v")
            tree = screen.query_one("#conversation-tree", Tree)
            assert len(tree.root.children) > 0
            assert "02-verifier" not in tree.root.children[0].label
            assert screen._reviews

    @pytest.mark.asyncio
    async def test_refresh_browser_survives_removed_directory(self, snapshot: DaemonStatusSnapshot) -> None:
        browser = MissingDirectoryConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            screen.action_refresh_browser()
            await pilot.pause()
            assert "/transcripts/owner_repo_42" in str(screen.query_one("#error").render())

    @pytest.mark.asyncio
    async def test_selecting_file_renders_transcript(self, snapshot: DaemonStatusSnapshot) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", Tree)
            review_node = tree.root.children[0]
            session_node = review_node.children[0]
            tree.select_node(session_node.children[1])
            await pilot.pause()
            assert "verifier line" in screen.query_one(
                "#conversation-view", ConversationContentView
            ).render_line(0).text
            assert "02-verifier.md" in str(screen.query_one("#conversation-path").render())


    @pytest.mark.asyncio
    async def test_focused_tree_space_toggles_review_and_session_branches(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", ConversationTree)
            tree.focus()
            review_node = tree.root.children[0]
            session_node = review_node.children[0]
            assert tree.cursor_node is review_node

            await pilot.press("space")
            assert not review_node.is_expanded
            await pilot.press("space")
            assert review_node.is_expanded

            tree.move_cursor(session_node)
            await pilot.press("space")
            assert not session_node.is_expanded
            await pilot.press("space")
            assert session_node.is_expanded


    @pytest.mark.asyncio
    async def test_vim_tree_h_and_l_keep_focus_and_toggle_branch(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.VIM, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", ConversationTree)
            tree.focus()
            review_node = tree.root.children[0]
            assert tree.cursor_node is review_node

            await pilot.press("h")
            assert not review_node.is_expanded
            assert screen.focused is tree

            await pilot.press("l")
            assert review_node.is_expanded
            assert screen.focused is tree


    @pytest.mark.asyncio
    async def test_session_collapse_survives_refresh_and_filter_rebuild(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", ConversationTree)
            session_node = tree.root.children[0].children[0]
            await pilot.pause()
            tree.focus()
            tree.move_cursor(session_node)
            assert tree.cursor_node is session_node
            await pilot.press("space")
            await pilot.pause()
            assert not session_node.is_expanded

            screen.action_refresh_browser()
            await pilot.pause()
            session_node = screen.query_one("#conversation-tree", ConversationTree).root.children[0].children[0]
            assert not session_node.is_expanded

            search = screen.query_one("#conversation-search", Input)
            search.value = "missing"
            screen.action_refresh_browser()
            await pilot.pause()
            assert not screen.query_one("#conversation-tree", ConversationTree).root.children

            search.value = ""
            screen.action_refresh_browser()
            await pilot.pause()
            session_node = screen.query_one("#conversation-tree", ConversationTree).root.children[0].children[0]
            assert not session_node.is_expanded


    @pytest.mark.asyncio
    async def test_immediate_rebuild_preserves_pending_tree_toggle_state(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", ConversationTree)
            tree.focus()
            session_node = tree.root.children[0].children[0]
            tree.move_cursor(session_node)

            assert tree.handle_navigation_key("space") is True
            assert not session_node.is_expanded

            screen.action_refresh_browser()
            tree = screen.query_one("#conversation-tree", ConversationTree)
            assert not tree.root.children[0].children[0].is_expanded

            search = screen.query_one("#conversation-search", Input)
            search.value = "missing"
            screen.action_refresh_browser()
            search.value = ""
            screen.action_refresh_browser()
            await pilot.pause()

            tree = screen.query_one("#conversation-tree", ConversationTree)
            session_node = tree.root.children[0].children[0]
            assert not session_node.is_expanded

            tree.focus()
            tree.move_cursor(session_node)
            assert tree.cursor_node is session_node
            assert tree.handle_navigation_key("space") is True
            assert session_node.is_expanded

            screen.action_refresh_browser()
            assert screen.query_one("#conversation-tree", ConversationTree).root.children[0].children[
                0
            ].is_expanded

    @pytest.mark.asyncio
    async def test_transcript_files_are_non_expandable_and_show_filenames(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            session_node = screen.query_one("#conversation-tree", ConversationTree).root.children[0].children[0]
            file_nodes = session_node.children
            assert len(file_nodes) == 2
            assert all(not node.allow_expand for node in file_nodes)
            labels = [str(node.label) for node in file_nodes]
            assert "01-reviewer.md" in labels[0]
            assert "02-verifier.md" in labels[1]


    @pytest.mark.asyncio
    async def test_set_navigation_mode_updates_live_conversation_tree(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", ConversationTree)
            tree.move_cursor(tree.root)

            screen.set_navigation_mode(NavigationMode.VIM)

            assert tree.handle_navigation_key("j") is True
            assert tree.cursor_node is tree.root.children[0]


    @pytest.mark.asyncio
    async def test_conversation_tree_uses_human_readable_labels(
        self, snapshot: DaemonStatusSnapshot,
    ) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            tree = screen.query_one("#conversation-tree", Tree)
            review_node = tree.root.children[0]
            session_node = review_node.children[0]
            file_node = session_node.children[0]
            assert "owner/repo #42" in str(review_node.label)
            assert "Session" in str(session_node.label)
            assert "Reviewer" in str(file_node.label)
            assert "01-reviewer.md" in str(file_node.label)

    @pytest.mark.asyncio
    async def test_transcript_supports_horizontal_and_vertical_vim_scrolling(
        self, snapshot: DaemonStatusSnapshot
    ) -> None:
        browser = FakeConversationBrowser()
        browser.contents[browser.first.path] = (
            f"{'x' * 160}\n" + "\n".join(f"row {index}" for index in range(40))
        )
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.VIM, browser)

        async with ReviewApp(screen).run_test(size=(60, 20)) as pilot:
            await pilot.pause()
            view = screen.query_one("#conversation-view", NavigationRichLog)
            view.focus()
            view.scroll_to(y=0, animate=False)
            await pilot.pause()
            initial_y = view.scroll_y
            assert view.scroll_x == 0
            await pilot.press("l")
            assert view.virtual_size.width > view.size.width
            assert view.scroll_x > 0
            await pilot.press("j")
            assert view.scroll_y > initial_y

    def test_matching_review_without_browser_returns_false(self, snapshot: DaemonStatusSnapshot) -> None:
        screen = ActiveReviewScreen(lambda: snapshot)
        review = ConversationReview("owner_repo_42", Path("/transcripts/owner_repo_42"))

        assert screen._matches_review(review, "session") is False

    @pytest.mark.asyncio
    async def test_live_view_replaces_empty_content_before_appending(self, snapshot: DaemonStatusSnapshot) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            view = screen.query_one("#conversation-view", ConversationContentView)
            view.show_content("")
            view.show_content("new content")
            await pilot.pause()
            rendered = "\\n".join(view.render_line(index).text for index in range(10))
            assert "(empty conversation)" not in rendered
            assert "new content" in rendered

    @pytest.mark.asyncio
    async def test_watch_live_opens_content_only_screen(self, snapshot: DaemonStatusSnapshot) -> None:
        browser = FakeConversationBrowser()
        screen = ActiveReviewScreen(lambda: snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            screen.action_watch_live()
            await pilot.pause()
            live_screen = pilot.app.screen_stack[-1]
            assert live_screen is not screen
            assert not live_screen.query("#conversation-search")
            assert not live_screen.query("#conversation-tree")
            assert "review line" in live_screen.query_one("ConversationContentView").render_line(0).text

    @pytest.mark.asyncio
    async def test_watch_live_switches_to_new_conversation_file(self, snapshot: DaemonStatusSnapshot) -> None:
        browser = FakeConversationBrowser()
        inactive_snapshot = replace(
            snapshot,
            runtime_status=replace(snapshot.runtime_status, current_review=None),
        )
        screen = ActiveReviewScreen(lambda: inactive_snapshot, NavigationMode.ARROWS, browser)

        async with ReviewApp(screen).run_test() as pilot:
            await pilot.pause()
            screen.action_watch_live()
            browser.live_file = browser.second
            await pilot.pause()
            live_screen = pilot.app.screen_stack[-1]
            view = live_screen.query_one("ConversationContentView")
            view.refresh_content()
            await pilot.pause()
            rendered = "\n".join(view.render_line(index).text for index in range(10))
            assert "review line" not in rendered
            assert "verifier line" in rendered
