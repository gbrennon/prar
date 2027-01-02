from __future__ import annotations

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Static

from pr_auto_reviewer.presentation.tui.components.conversation_tree import (
    ConversationTree,
)
from pr_auto_reviewer.presentation.tui.components.navigation import NavigationMode


class ConversationTreeApp(App[None]):
    def __init__(self, mode: NavigationMode) -> None:
        super().__init__()
        self._tree = ConversationTree("Conversations", mode=mode, id="conversation-tree")
        self.selected: object | None = None

    def compose(self) -> ComposeResult:
        yield Static("root", id="root")
        yield self._tree

    def on_mount(self) -> None:
        branch = self._tree.root.add("Branch", data="branch")
        branch.add_leaf("Leaf", data="leaf")
        self._tree.root.add_leaf("Sibling", data="sibling")
        self._tree.root.expand()
        branch.expand()
        self._tree.move_cursor(branch)

    def on_tree_node_selected(self, event: ConversationTree.NodeSelected) -> None:
        self.selected = event.node.data


@pytest.mark.asyncio
async def test_vim_h_collapses_expanded_branch() -> None:
    async with ConversationTreeApp(NavigationMode.VIM).run_test() as pilot:
        tree = pilot.app._tree
        branch = tree.root.children[0]
        tree.move_cursor(branch)

        assert tree.handle_navigation_key("h") is True
        assert branch.is_expanded is False
        assert tree.cursor_node is branch


@pytest.mark.asyncio
async def test_vim_l_expands_then_descends_into_expanded_branch() -> None:
    async with ConversationTreeApp(NavigationMode.VIM).run_test() as pilot:
        tree = pilot.app._tree
        branch = tree.root.children[0]
        branch.collapse()
        tree.move_cursor(branch)

        assert tree.handle_navigation_key("l") is True
        assert branch.is_expanded is True
        assert tree.cursor_node is branch

        assert tree.handle_navigation_key("l") is True
        assert tree.cursor_node is branch.children[0]


@pytest.mark.asyncio
async def test_vim_j_and_k_move_between_visible_nodes() -> None:
    async with ConversationTreeApp(NavigationMode.VIM).run_test() as pilot:
        tree = pilot.app._tree
        branch = tree.root.children[0]
        leaf = branch.children[0]
        tree.move_cursor(branch)

        assert tree.handle_navigation_key("j") is True
        assert tree.cursor_node is leaf
        assert tree.handle_navigation_key("k") is True
        assert tree.cursor_node is branch


@pytest.mark.asyncio
async def test_vim_k_from_displayed_root_stays_at_root() -> None:
    async with ConversationTreeApp(NavigationMode.VIM).run_test() as pilot:
        tree = pilot.app._tree
        tree.move_cursor(tree.root)

        assert tree.handle_navigation_key("k") is True
        assert tree.cursor_node is tree.root


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", list(NavigationMode))
async def test_space_toggles_current_branch_in_every_mode(mode: NavigationMode) -> None:
    async with ConversationTreeApp(mode).run_test() as pilot:
        tree = pilot.app._tree
        branch = tree.root.children[0]
        tree.move_cursor(branch)

        assert branch.is_expanded is True
        assert tree.handle_navigation_key("space") is True
        assert branch.is_expanded is False
        assert tree.handle_navigation_key("space") is True
        assert branch.is_expanded is True


@pytest.mark.asyncio
async def test_enter_selects_current_leaf_through_tree_selection() -> None:
    async with ConversationTreeApp(NavigationMode.ARROWS).run_test() as pilot:
        tree = pilot.app._tree
        leaf = tree.root.children[0].children[0]
        tree.move_cursor(leaf)

        assert tree.handle_navigation_key("enter") is True
        await pilot.pause()
        assert pilot.app.selected == "leaf"


@pytest.mark.parametrize(
    ("mode", "required_labels"),
    [
        (NavigationMode.ARROWS, ("Tab", "Arrow", "Space", "Enter")),
        (NavigationMode.VIM, ("Tab", "j/k", "h/l", "Space", "Enter")),
        (NavigationMode.EMACS, ("Tab", "Arrow", "Space", "Enter")),
    ],
)
def test_key_hints_are_mode_appropriate(
    mode: NavigationMode, required_labels: tuple[str, ...]
) -> None:
    hints = ConversationTree.key_hints(mode)
    rendered = " ".join(f"{key} {description}" for key, description in hints)

    for label in required_labels:
        assert label in rendered
