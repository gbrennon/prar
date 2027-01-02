from __future__ import annotations

from enum import StrEnum

from textual.containers import Container
from textual.screen import Screen
from textual.widget import Widget


class NavigationOrientation(StrEnum):
    """Visual orientation used to select directional focus keys."""

    HORIZONTAL = "horizontal"
    VERTICAL = "vertical"


class NavigationContainer(Container):
    """Container with an explicit orientation for keyboard focus movement."""

    def __init__(
        self,
        *children: Widget,
        orientation: NavigationOrientation = NavigationOrientation.VERTICAL,
        **kwargs: object,
    ) -> None:
        super().__init__(*children, **kwargs)
        self.orientation = orientation
        self.styles.layout = orientation.value


class NavigationFocusTraversal:
    """Move focus through the oriented containers surrounding a widget."""

    @classmethod
    def move(
        cls,
        widget: Widget,
        orientation: NavigationOrientation,
        forward: bool,
    ) -> bool:
        """Move focus in an orientation, bubbling outward at local edges."""
        for container in cls._oriented_ancestors(widget):
            if cls._orientation_of(container) is not orientation:
                continue
            focusable = cls._owned_focusable(container)
            target = cls._target(container, widget, focusable, forward)
            if target is not None:
                target.focus()
                return True
        return False

    @classmethod
    def _oriented_ancestors(cls, widget: Widget) -> tuple[Widget, ...]:
        ancestors: list[Widget] = []
        current: Widget | None = widget
        while current is not None:
            if cls._orientation_of(current) is not None:
                ancestors.append(current)
            current = current.parent
        return tuple(ancestors)

    @classmethod
    def _owned_focusable(cls, container: Widget) -> tuple[Widget, ...]:
        return tuple(
            candidate
            for candidate in container.walk_children()
            if candidate.can_focus and candidate.display
        )

    @classmethod
    def _nearest_oriented_ancestor(cls, widget: Widget) -> Widget | None:
        current: Widget | None = widget
        while current is not None:
            if cls._orientation_of(current) is not None:
                return current
            current = current.parent
        return None

    @classmethod
    def _target(
        cls,
        container: Widget,
        current: Widget,
        focusable: tuple[Widget, ...],
        forward: bool,
    ) -> Widget | None:
        current_group = cls._nearest_oriented_ancestor(current)
        if current_group is container:
            index = focusable.index(current) + (1 if forward else -1)
            return focusable[index] if 0 <= index < len(focusable) else None
        candidates = tuple(
            candidate
            for candidate in focusable
            if cls._nearest_oriented_ancestor(candidate) is not current_group
        )
        nodes = container.walk_children(with_self=True)
        current_index = nodes.index(current)
        ordered = tuple(
            candidate
            for candidate in candidates
            if (nodes.index(candidate) > current_index) == forward
        )
        return (ordered[0] if forward else ordered[-1]) if ordered else None

    @staticmethod
    def _orientation_of(widget: Widget) -> NavigationOrientation | None:
        orientation = getattr(widget, "orientation", None)
        if isinstance(orientation, NavigationOrientation):
            return orientation
        return NavigationOrientation.VERTICAL if isinstance(widget, Screen) else None

