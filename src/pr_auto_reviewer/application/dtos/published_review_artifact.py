"""Published review bodies emitted by a publisher."""

from dataclasses import dataclass

from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId


@dataclass(frozen=True)
class PublishedReviewArtifact:
    """A rendered review body successfully emitted by a publisher."""

    pr_id: PullRequestId
    body: str
    publication_kind: str
    event: str | None = None
