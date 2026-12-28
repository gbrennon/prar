"""Serialize published review artifacts as JSON-shaped socket payloads."""

from __future__ import annotations

from pr_auto_reviewer.application.dtos.primitive_json import JsonObject, JsonValue
from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId


class PublishedReviewArtifactCodec:
    """Serialize and validate published review artifacts for IPC."""

    _TYPE = "review_published"
    _KINDS = frozenset({"formal_review", "comment", "terminal"})

    @classmethod
    def to_payload(cls, artifact: PublishedReviewArtifact) -> JsonObject:
        """Return the artifact as a JSON-shaped socket envelope."""
        return {
            "type": cls._TYPE,
            "repository": artifact.pr_id.repository,
            "pull_request": artifact.pr_id.number,
            "publication_kind": artifact.publication_kind,
            "event": artifact.event,
            "body": artifact.body,
        }

    @classmethod
    def from_payload(cls, payload: JsonObject) -> PublishedReviewArtifact:
        """Restore an artifact from a validated JSON-shaped socket envelope."""
        cls._validate_type(payload)
        publication_kind = cls._publication_kind(payload)
        event = cls._event(payload)
        cls._validate_event(publication_kind, event)
        return PublishedReviewArtifact(
            pr_id=PullRequestId(
                cls._repository(payload),
                cls._pull_request(payload),
            ),
            body=cls._body(payload),
            publication_kind=publication_kind,
            event=event,
        )

    @classmethod
    def _validate_type(cls, payload: JsonObject) -> None:
        """Validate the socket envelope type."""
        if not isinstance(payload, dict) or payload.get("type") != cls._TYPE:
            raise ValueError("payload type must be review_published")

    @classmethod
    def _repository(cls, payload: JsonObject) -> str:
        """Read a non-empty repository name."""
        value = payload.get("repository")
        if not isinstance(value, str) or not value:
            raise ValueError("repository must be a non-empty string")
        return value

    @classmethod
    def _pull_request(cls, payload: JsonObject) -> int:
        """Read a positive pull-request number."""
        value = payload.get("pull_request")
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("pull_request must be a positive integer")
        return value

    @classmethod
    def _publication_kind(cls, payload: JsonObject) -> str:
        """Read a supported publication kind."""
        value = payload.get("publication_kind")
        if not isinstance(value, str) or value not in cls._KINDS:
            raise ValueError("publication_kind is invalid")
        return value

    @classmethod
    def _body(cls, payload: JsonObject) -> str:
        """Read a non-empty rendered review body."""
        value = payload.get("body")
        if not isinstance(value, str) or not value:
            raise ValueError("body must be a non-empty string")
        return value

    @classmethod
    def _event(cls, payload: JsonObject) -> str | None:
        """Read an optional publication event."""
        value: JsonValue = payload.get("event")
        if value is not None and not isinstance(value, str):
            raise ValueError("event must be a string or null")
        return value

    @classmethod
    def _validate_event(cls, publication_kind: str, event: str | None) -> None:
        """Validate the event shape required by each publication kind."""
        if publication_kind == "formal_review" and event is None:
            raise ValueError("formal_review requires an event")
        if publication_kind != "formal_review" and event is not None:
            raise ValueError("comment and terminal artifacts require a null event")
