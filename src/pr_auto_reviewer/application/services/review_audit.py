"""Historical remediation audit preparation."""

from __future__ import annotations

from datetime import UTC, datetime

from pr_auto_reviewer.application.ports.outbound.command_bus_port import CommandBusPort
from pr_auto_reviewer.domain.entities.pull_request import PullRequest
from pr_auto_reviewer.domain.entities.review_finding import ReviewFinding
from pr_auto_reviewer.domain.messages.commands.audit_remediation_command import (
    AuditRemediationCommand,
)
from pr_auto_reviewer.domain.services.review_history_policy import ReviewHistoryPolicy
from pr_auto_reviewer.domain.value_objects.pull_request_diff import PullRequestDiff
from pr_auto_reviewer.domain.value_objects.review_audit_result import ReviewAuditResult
from pr_auto_reviewer.domain.value_objects.review_finding_lifecycle import (
    ReviewFindingLifecycle,
)


class ReviewAudit:
    """Run historical remediation auditing through the optional command bus."""

    def __init__(
        self, command_bus: CommandBusPort | None, history_policy: ReviewHistoryPolicy
    ) -> None:
        self._command_bus = command_bus
        self._history_policy = history_policy

    def audit(self, pr: PullRequest, diff: PullRequestDiff) -> ReviewAuditResult:
        """Return a complete audit or a fail-closed historical projection."""
        if self._command_bus is None or diff.clone_path is None:
            return self._history_policy.fail_closed(pr, diff)
        result = self._command_bus.dispatch(
            AuditRemediationCommand(
                prior_items=list(pr.historical_findings()),
                prior_suggestions=list(pr.historical_suggestions()),
                prior_lifecycles=pr.lifecycles,
                repo_path=diff.clone_path,
                changed_files=diff.changed_paths,
                review_session=datetime.now(UTC).strftime("%Y%m%d_%H%M%S"),
                base_sha=str(diff.base_sha) if diff.base_sha else "",
                current_sha=str(diff.head_sha),
            )
        )
        if self._valid(result, pr):
            return result
        fallback = self._history_policy.fail_closed(pr, diff)
        if isinstance(result, ReviewAuditResult):
            return self._merge_partial(result, fallback)
        return fallback

    def _merge_partial(
        self, result: ReviewAuditResult, fallback: ReviewAuditResult
    ) -> ReviewAuditResult:
        return ReviewAuditResult(
            items=self._merge_records(fallback.items, result.items),
            suggestions=self._merge_records(fallback.suggestions, result.suggestions),
            lifecycles=self._merge_lifecycles(fallback.lifecycles, result.lifecycles),
            audit_sha=result.audit_sha or fallback.audit_sha,
        )

    def _merge_records(
        self,
        fallback: tuple[ReviewFinding, ...],
        audited: tuple[ReviewFinding, ...],
    ) -> tuple[ReviewFinding, ...]:
        records = {record.id: record for record in fallback if record.id}
        records.update({record.id: record for record in audited if record.id})
        return tuple(records.values())

    def _merge_lifecycles(
        self,
        fallback: tuple[ReviewFindingLifecycle, ...],
        audited: tuple[ReviewFindingLifecycle, ...],
    ) -> tuple[ReviewFindingLifecycle, ...]:
        lifecycles = {lifecycle.item_id: lifecycle for lifecycle in fallback}
        lifecycles.update({lifecycle.item_id: lifecycle for lifecycle in audited})
        return tuple(lifecycles.values())

    def _valid(self, result: object, pr: PullRequest) -> bool:
        return isinstance(result, ReviewAuditResult) and self._history_policy.audit_covers_history(pr, result)
