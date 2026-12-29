from collections.abc import Callable

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)


class FakeReviewPublisherPort:
    def __init__(
        self,
        publish_callback: Callable[[], tuple[PublishedReviewArtifact, ...]],
    ) -> None:
        self._publish_callback = publish_callback

    def publish(self, pr_id, review, diff=None):
        return self._publish_callback()
