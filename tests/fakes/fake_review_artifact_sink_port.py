from collections.abc import Callable

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)


class FakeReviewArtifactSinkPort:
    def __init__(
        self,
        publish_callback: Callable[[PublishedReviewArtifact], None],
    ) -> None:
        self._publish_callback = publish_callback

    def publish(self, artifact: PublishedReviewArtifact) -> None:
        self._publish_callback(artifact)
