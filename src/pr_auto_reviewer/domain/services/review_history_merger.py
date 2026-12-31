"""Merge current review records with audited historical evidence."""

from __future__ import annotations

from dataclasses import replace

from ..entities.review_finding import ReviewFinding
from ..value_objects.code_review import CodeReview
from ..value_objects.review_audit_result import ReviewAuditResult
from ..value_objects.sub_review_guardrails import SubReviewGuardrails
from .review_finding_factory import ReviewFindingFactory
from .review_history_entry_merger import ReviewHistoryEntryMerger


class ReviewHistoryMerger:
    """Merge audited records while retaining lifecycle and identity semantics."""

    def __init__(self) -> None:
        self._entry_merger = ReviewHistoryEntryMerger()

    def merge(
        self,
        review: CodeReview,
        audit: ReviewAuditResult | None,
        reserved_ids: frozenset[str],
        review_contains_audit: bool = False,
        historical_items: tuple[ReviewFinding, ...] = (),
        historical_suggestions: tuple[ReviewFinding, ...] = (),
    ) -> CodeReview:
        """Return *review* merged with audited records and fresh entries."""
        audited_items, audited_suggestions = (
            (audit.items, audit.suggestions) if audit else ((), ())
        )
        historical_ids = {
            item.id for item in (*audited_items, *audited_suggestions) if item.id
        }
        reserved = set(reserved_ids) | historical_ids
        fresh_items = self._entry_merger.merge(
            review.items,
            audited_items,
            reserved,
            review_contains_audit,
            historical_items,
        )
        fresh_suggestions = self._entry_merger.merge(
            review.suggestions,
            audited_suggestions,
            reserved,
            review_contains_audit,
            historical_suggestions,
        )
        praise = self._merge_praise(review.praise, reserved)
        merged_items = list(audited_items) + fresh_items
        merged_suggestions = list(audited_suggestions) + fresh_suggestions
        verdict = SubReviewGuardrails().reconcile(review.verdict, merged_items)
        return replace(
            review,
            items=merged_items,
            suggestions=merged_suggestions,
            praise=praise,
            verdict=verdict,
            audit_sha=audit.audit_sha if audit else review.audit_sha,
        )

    def suppress_terminal_duplicates(
        self,
        review: CodeReview,
        historical_items: tuple[ReviewFinding, ...],
        historical_suggestions: tuple[ReviewFinding, ...],
    ) -> CodeReview:
        """Remove fresh records that repeat terminal historical findings."""
        return replace(
            review,
            items=self._entry_merger.suppress_terminal_duplicates(
                review.items, historical_items,
            ),
            suggestions=self._entry_merger.suppress_terminal_duplicates(
                review.suggestions, historical_suggestions,
            ),
        )

    def _merge_praise(
        self,
        entries: list[ReviewFinding],
        reserved: set[str],
    ) -> list[ReviewFinding]:
        praise = []
        for entry in entries:
            if not entry.id or entry.id in reserved:
                entry = replace(
                    entry, id=ReviewFindingFactory.generate_id(frozenset(reserved))
                )
            reserved.add(entry.id)
            praise.append(entry)
        return praise
