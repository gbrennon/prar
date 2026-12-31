"""Calculate normalized identities for review history entries."""

import re

from ..entities.review_finding import ReviewFinding


class ReviewHistoryEntryIdentity:
    _MIN_DESCRIPTION_SIMILARITY = 0.20
    """Calculate normalized identities used when merging review entries."""

    def signature(self, item: ReviewFinding) -> tuple[str, str]:
        """Return the normalized path and content identity for *item*."""
        code = " ".join(item.current_code.split())
        path = str(item.file_path) if item.file_path else ""
        if code:
            return path, code
        return self.description_signature(item)

    def description_signature(self, item: ReviewFinding) -> tuple[str, str]:
        """Return the normalized path and description identity for *item*."""
        path = str(item.file_path) if item.file_path else ""
        return path, " ".join(item.description.split())

    def is_semantic_duplicate(
        self, candidate: ReviewFinding, historical: ReviewFinding,
    ) -> bool:
        """Return whether two records describe the same resolved issue."""
        if candidate.id and candidate.id == historical.id:
            return False
        if candidate.file_path != historical.file_path:
            return False
        same_signature = self.signature(candidate) == self.signature(historical)
        same_description = (
            self.description_signature(candidate)
            == self.description_signature(historical)
        )
        if same_signature and same_description:
            return False
        first = self._description_tokens(candidate)
        second = self._description_tokens(historical)
        if not first or not second:
            return False
        similarity = len(first & second) / len(first | second)
        return similarity >= self._MIN_DESCRIPTION_SIMILARITY

    def _description_tokens(self, item: ReviewFinding) -> frozenset[str]:
        return frozenset(re.findall(r"[a-z0-9]+", item.description.lower()))
