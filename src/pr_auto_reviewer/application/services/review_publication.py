"""Review publication and immutable pull-request recording."""

from __future__ import annotations

from pr_auto_reviewer.application.ports.outbound.review_artifact_sink_port import (
    ReviewArtifactSinkPort,
)
from pr_auto_reviewer.application.ports.outbound.review_publisher_port import (
    ReviewPublisherPort,
)
from pr_auto_reviewer.domain.entities.pull_request import PullRequest
from pr_auto_reviewer.domain.messages.commands.review_pull_request_command import (
    ReviewPullRequestCommand,
)
from pr_auto_reviewer.domain.ports.logger_port import LoggerPort
from pr_auto_reviewer.domain.value_objects.code_review import CodeReview
from pr_auto_reviewer.domain.value_objects.pull_request_diff import PullRequestDiff


class ReviewPublication:
    """Publish a review and record its immutable platform metadata."""

    def __init__(
        self,
        publisher: ReviewPublisherPort,
        logger: LoggerPort,
        review_artifact_sink: ReviewArtifactSinkPort | None = None,
    ) -> None:
        self._publisher = publisher
        self._logger = logger
        self._review_artifact_sink = review_artifact_sink

    def publish_and_record(
        self,
        command: ReviewPullRequestCommand,
        review: CodeReview,
        diff: PullRequestDiff,
        pr: PullRequest,
    ) -> PullRequest:
        """Publish review evidence and return the updated aggregate."""
        self._logger.info("Publishing review to platform...")
        artifacts = self._publisher.publish(command.pr_id, review, diff)
        if self._review_artifact_sink is not None:
            for artifact in artifacts:
                self._review_artifact_sink.publish(artifact)
        if command.review_request_event_id is not None:
            pr = pr.record_review_request_event(command.review_request_event_id)
        if command.latest_review_id is not None:
            pr = pr.record_platform_review(
                command.latest_review_id, command.latest_review_dismissed
            )
        return pr.add_review(review, command.head_sha)
