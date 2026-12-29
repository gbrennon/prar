"""ReviewArtifactSinkPort — deliver successfully published review artifacts."""

from typing import Protocol

from ....application.dtos.published_review_artifact import PublishedReviewArtifact


class ReviewArtifactSinkPort(Protocol):
    def publish(self, artifact: PublishedReviewArtifact) -> None:
        ...
