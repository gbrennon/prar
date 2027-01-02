from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from textual.widgets import Tree

from pr_auto_reviewer.presentation.tui.components.navigation import NavigationMode


class ConversationTree(Tree[object]):
    """Conversation explorer with explicit mode-aware cursor and branch controls."""

    def __init__(self, *args: object, mode: NavigationMode, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._navigation_mode = mode

    def set_navigation_mode(self, mode: NavigationMode) -> None:
        """Change the navigation mode used for conversation controls."""
        self._navigation_mode = mode

    def handle_navigation_key(self, key: str) -> bool:
        """Handle keys owned by the focused conversation tree."""
        if key in {"j", "k"}:
            return self._handle_linear_navigation(key)
        if key in {"h", "l"}:
            return self._handle_branch_navigation(key)
        if key == "space":
            return self._toggle_cursor()
        if key == "enter":
            return self._select_cursor()
        return False

    def _handle_linear_navigation(self, key: str) -> bool:
        if self._navigation_mode is not NavigationMode.VIM:
            return False
        self._move_visible(self.cursor_node, key == "j")
        return True

    def _handle_branch_navigation(self, key: str) -> bool:
        if self._navigation_mode is not NavigationMode.VIM:
            return False
        if key == "h":
            return self._collapse_or_parent()
        return self._expand_or_child()

    def _collapse_or_parent(self) -> bool:
        node = self.cursor_node
        if node is not None and node.children and node.is_expanded:
            node.collapse()
        elif node is not None and node.parent is not None:
            self.move_cursor(node.parent)
        return True

    def _expand_or_child(self) -> bool:
        node = self.cursor_node
        if node is not None and node.children and not node.is_expanded:
            node.expand()
        elif node is not None and node.children:
            self.move_cursor(node.children[0])
        return True

    def _toggle_cursor(self) -> bool:
        node = self.cursor_node
        if node is not None:
            node.toggle()
        return True

    def _select_cursor(self) -> bool:
        node = self.cursor_node
        if node is not None:
            self.select_node(node)
        return True

    @classmethod
    def key_hints(cls, mode: NavigationMode) -> tuple[tuple[str, str], ...]:
        """Return mode-specific hints for reaching and using the conversation tree."""
        if mode is NavigationMode.VIM:
            return (
                ("Tab", "Focus tree"),
                ("j/k", "Move"),
                ("h/l", "Collapse/expand"),
                ("Space", "Toggle branch"),
                ("Enter", "Select file"),
            )
        return (
            ("Tab", "Focus tree"),
            ("Arrow keys", "Move"),
            ("Space", "Toggle branch"),
            ("Enter", "Select file"),
        )

    def _move_visible(self, node: Any, forward: bool) -> None:
        visible = tuple(self._visible_nodes(self.root))
        if not visible:
            return
        if node not in visible:
            self.move_cursor(visible[0 if forward else -1])
            return
        index = visible.index(node)
        target_index = min(index + 1, len(visible) - 1) if forward else max(index - 1, 0)
        self.move_cursor(visible[target_index])

    def _visible_nodes(self, node: Any) -> Iterator[Any]:
        yield node
        if not node.is_expanded:
            return
        for child in node.children:
            yield from self._visible_nodes(child)
