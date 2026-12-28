import pytest

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)
from pr_auto_reviewer.application.dtos.published_review_artifact_codec import (
    PublishedReviewArtifactCodec,
)
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId


class TestPublishedReviewArtifactCodec:
    @pytest.mark.parametrize(
        ("publication_kind", "event"),
        [("formal_review", "APPROVE"), ("comment", None), ("terminal", None)],
    )
    def test_round_trips_artifact_payload(
        self, publication_kind: str, event: str | None
    ) -> None:
        artifact = PublishedReviewArtifact(
            pr_id=PullRequestId("owner/name", 123),
            body="Rendered review body",
            publication_kind=publication_kind,
            event=event,
        )

        payload = PublishedReviewArtifactCodec.to_payload(artifact)
        restored = PublishedReviewArtifactCodec.from_payload(payload)

        assert payload == {
            "type": "review_published",
            "repository": "owner/name",
            "pull_request": 123,
            "publication_kind": publication_kind,
            "event": event,
            "body": "Rendered review body",
        }
        assert restored == artifact

    @pytest.mark.parametrize(
        "payload",
        [
            {
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "comment",
                "event": None,
                "body": "body",
            },
            {
                "type": "other",
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "comment",
                "event": None,
                "body": "body",
            },
            {
                "type": "review_published",
                "repository": "",
                "pull_request": 123,
                "publication_kind": "comment",
                "event": None,
                "body": "body",
            },
            {
                "type": "review_published",
                "repository": "owner/name",
                "pull_request": "123",
                "publication_kind": "comment",
                "event": None,
                "body": "body",
            },
            {
                "type": "review_published",
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "unknown",
                "event": None,
                "body": "body",
            },
            {
                "type": "review_published",
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "comment",
                "event": None,
                "body": "",
            },
            {
                "type": "review_published",
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "comment",
                "event": "COMMENT",
                "body": "body",
            },
            {
                "type": "review_published",
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "terminal",
                "event": "COMMENT",
                "body": "body",
            },
            {
                "type": "review_published",
                "repository": "owner/name",
                "pull_request": 123,
                "publication_kind": "formal_review",
                "event": None,
                "body": "body",
            },
        ],
    )
    def test_rejects_malformed_payload(self, payload: dict[str, object]) -> None:
        with pytest.raises(ValueError):
            PublishedReviewArtifactCodec.from_payload(payload)
