import pytest

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)
from pr_auto_reviewer.application.services.review_publication import ReviewPublication
from pr_auto_reviewer.domain.entities.pull_request import PullRequest
from pr_auto_reviewer.domain.messages.commands.review_pull_request_command import (
    ReviewPullRequestCommand,
)
from pr_auto_reviewer.domain.value_objects.code_review import CodeReview
from pr_auto_reviewer.domain.value_objects.commit_sha import CommitSha
from pr_auto_reviewer.domain.value_objects.pull_request_diff import PullRequestDiff
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId
from pr_auto_reviewer.domain.value_objects.review_verdict import ReviewVerdict
from tests.fakes.fake_logger import FakeLogger
from tests.fakes.fake_review_artifact_sink_port import FakeReviewArtifactSinkPort
from tests.fakes.fake_review_publisher_port import FakeReviewPublisherPort


class TestReviewPublication:
    def _fixtures(self) -> tuple[ReviewPullRequestCommand, CodeReview, PullRequestDiff, PullRequest]:
        pr_id = PullRequestId("owner/name", 7)
        sha = CommitSha("abc123")
        command = ReviewPullRequestCommand(
            pr_id=pr_id,
            head_sha=sha,
            title="title",
        )
        review = CodeReview(
            verdict=ReviewVerdict.APPROVED,
            reason="reason",
            summary="summary",
            items=[],
            model_used="model",
        )
        diff = PullRequestDiff(pr_id=pr_id, head_sha=sha, diff_content="")
        return command, review, diff, PullRequest(id=pr_id, title="title", head_sha=sha)

    def test_delivers_returned_artifacts_after_publication(self) -> None:
        command, review, diff, pr = self._fixtures()
        artifacts = (
            PublishedReviewArtifact(command.pr_id, "formal", "formal_review", "APPROVE"),
            PublishedReviewArtifact(command.pr_id, "comment", "comment"),
        )
        publication_events: list[str] = []
        publisher = FakeReviewPublisherPort(
            lambda: publication_events.append("published") or artifacts,
        )
        received: list[tuple[bool, PublishedReviewArtifact]] = []
        sink = FakeReviewArtifactSinkPort(
            lambda artifact: received.append((bool(publication_events), artifact)),
        )

        ReviewPublication(publisher, FakeLogger(), sink).publish_and_record(
            command, review, diff, pr,
        )

        assert [artifact for published, artifact in received] == list(artifacts)
        assert all(published for published, _ in received)

    def test_publisher_failure_prevents_sink_delivery(self) -> None:
        command, review, diff, pr = self._fixtures()
        publisher = FakeReviewPublisherPort(
            lambda: (_ for _ in ()).throw(
                RuntimeError("platform publication failed"),
            ),
        )
        received: list[PublishedReviewArtifact] = []
        sink = FakeReviewArtifactSinkPort(received.append)

        with pytest.raises(RuntimeError, match="platform publication failed"):
            ReviewPublication(publisher, FakeLogger(), sink).publish_and_record(
                command, review, diff, pr,
            )

        assert received == []
