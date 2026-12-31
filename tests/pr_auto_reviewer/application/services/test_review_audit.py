from pathlib import Path

from pr_auto_reviewer.application.services.review_audit import ReviewAudit
from pr_auto_reviewer.domain.entities.pull_request import PullRequest
from pr_auto_reviewer.domain.entities.review_finding import ReviewFinding
from pr_auto_reviewer.domain.services.review_history_policy import ReviewHistoryPolicy
from pr_auto_reviewer.domain.value_objects.code_review import CodeReview
from pr_auto_reviewer.domain.value_objects.commit_sha import CommitSha
from pr_auto_reviewer.domain.value_objects.issue_category import IssueCategory
from pr_auto_reviewer.domain.value_objects.item_severity import ItemSeverity
from pr_auto_reviewer.domain.value_objects.pull_request_diff import PullRequestDiff
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId
from pr_auto_reviewer.domain.value_objects.review_audit_result import ReviewAuditResult
from pr_auto_reviewer.domain.value_objects.review_finding_status import (
    ReviewFindingStatus,
)
from pr_auto_reviewer.domain.value_objects.review_verdict import ReviewVerdict


class IncompleteAuditCommandBus:
    def __init__(self, result: ReviewAuditResult) -> None:
        self._result = result

    def dispatch(self, command: object) -> ReviewAuditResult:
        return self._result


class TestReviewAudit:
    def test_preserves_resolved_records_when_audit_omits_history(self, tmp_path: Path) -> None:
        first = ReviewFinding(
            id="first",
            severity=ItemSeverity.MAJOR,
            category=IssueCategory.BUG,
            file_path="src/one.py",
            description="First issue",
        )
        second = ReviewFinding(
            id="second",
            severity=ItemSeverity.MAJOR,
            category=IssueCategory.BUG,
            file_path="src/two.py",
            description="Second issue",
        )
        pr = PullRequest(
            id=PullRequestId("forgejo:owner/repo", 1),
            title="Test",
            head_sha=CommitSha("head"),
            reviews=[
                CodeReview(
                    verdict=ReviewVerdict.CHANGES_REQUESTED,
                    reason="Issues remain",
                    summary="Two issues",
                    items=[first, second],
                    model_used="test",
                )
            ],
        )
        resolved = ReviewFinding(
            id="first",
            severity=first.severity,
            category=first.category,
            file_path=first.file_path,
            description=first.description,
            status=ReviewFindingStatus.RESOLVED,
            status_explanation="Verified fixed",
        )
        diff = PullRequestDiff(
            pr_id=pr.id,
            head_sha=CommitSha("head"),
            base_sha=CommitSha("base"),
            diff_content="diff --git a/src/one.py b/src/one.py",
            file_contents={"src/one.py": ""},
            clone_path=tmp_path,
        )

        result = ReviewAudit(
            IncompleteAuditCommandBus(ReviewAuditResult(items=(resolved,))),
            ReviewHistoryPolicy(),
        ).audit(pr, diff)

        by_id = {item.id: item for item in result.items}
        assert by_id["first"].status is ReviewFindingStatus.RESOLVED
        assert by_id["second"].status is ReviewFindingStatus.OPEN
