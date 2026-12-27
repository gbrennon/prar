from pr_auto_reviewer.domain.entities.review_finding import ReviewFinding
from pr_auto_reviewer.domain.services.review_history_merger import ReviewHistoryMerger
from pr_auto_reviewer.domain.value_objects.code_review import CodeReview
from pr_auto_reviewer.domain.value_objects.issue_category import IssueCategory
from pr_auto_reviewer.domain.value_objects.item_severity import ItemSeverity
from pr_auto_reviewer.domain.value_objects.review_audit_result import ReviewAuditResult
from pr_auto_reviewer.domain.value_objects.review_finding_status import (
    ReviewFindingStatus,
)
from pr_auto_reviewer.domain.value_objects.review_verdict import ReviewVerdict


class TestReviewHistoryMerger:
    def test_resolved_blocking_finding_allows_approval(self) -> None:
        review = CodeReview(
            verdict=ReviewVerdict.CHANGES_REQUESTED,
            reason="Blocking finding was previously reported",
            summary="Audit the previous finding",
            items=[],
            model_used="test-model",
        )
        resolved_finding = ReviewFinding(
            severity=ItemSeverity.MAJOR,
            category=IssueCategory.BUG,
            file_path="src/main.py",
            description="Resolved issue",
            id="item-1",
            status=ReviewFindingStatus.RESOLVED,
        )

        result = ReviewHistoryMerger().merge(
            review,
            ReviewAuditResult(items=(resolved_finding,)),
            frozenset(),
        )

        assert result.verdict is ReviewVerdict.APPROVED

    def test_unresolved_blocking_finding_keeps_changes_requested(self) -> None:
        review = CodeReview(
            verdict=ReviewVerdict.APPROVED,
            reason="Review completed",
            summary="Audit the current findings",
            items=[],
            model_used="test-model",
        )
        open_finding = ReviewFinding(
            severity=ItemSeverity.MAJOR,
            category=IssueCategory.BUG,
            file_path="src/main.py",
            description="Open issue",
            id="item-1",
            status=ReviewFindingStatus.OPEN,
        )

        result = ReviewHistoryMerger().merge(
            review,
            ReviewAuditResult(items=(open_finding,)),
            frozenset(),
        )

        assert result.verdict is ReviewVerdict.CHANGES_REQUESTED

    def test_open_non_blocking_finding_allows_approval(self) -> None:
        review = CodeReview(
            verdict=ReviewVerdict.CHANGES_REQUESTED,
            reason="Previous review requested changes",
            summary="Audit the previous finding",
            items=[],
            model_used="test-model",
        )
        minor_finding = ReviewFinding(
            severity=ItemSeverity.MINOR,
            category=IssueCategory.BUG,
            file_path="src/main.py",
            description="Non-blocking issue",
            id="item-1",
            status=ReviewFindingStatus.OPEN,
        )

        result = ReviewHistoryMerger().merge(
            review,
            ReviewAuditResult(items=(minor_finding,)),
            frozenset(),
        )

        assert result.verdict is ReviewVerdict.APPROVED
