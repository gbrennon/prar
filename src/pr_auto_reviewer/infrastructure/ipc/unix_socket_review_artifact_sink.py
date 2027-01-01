"""Best-effort Unix-domain socket delivery for published review artifacts."""

from __future__ import annotations

import json
import re
import socket
from pathlib import Path

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)
from pr_auto_reviewer.application.dtos.published_review_artifact_codec import (
    PublishedReviewArtifactCodec,
)
from pr_auto_reviewer.application.ports.outbound.review_artifact_sink_port import (
    ReviewArtifactSinkPort,
)
from pr_auto_reviewer.domain.ports.logger_port import LoggerPort


class UnixSocketReviewArtifactSink(ReviewArtifactSinkPort):
    """Deliver each published review artifact to a local Unix socket."""

    _TIMEOUT_SECONDS = 1.0

    def __init__(
        self,
        socket_path: Path,
        logger: LoggerPort,
        archive_dir: Path | None = None,
    ) -> None:
        self._socket_path = socket_path
        self._logger = logger
        self._archive_dir = archive_dir

    def publish(self, artifact: PublishedReviewArtifact) -> None:
        """Archive and send one newline-delimited artifact envelope when possible."""
        try:
            payload = PublishedReviewArtifactCodec.to_payload(artifact)
            message = f"{json.dumps(payload, separators=(',', ':'))}\n".encode()
        except (TypeError, ValueError) as error:
            self._logger.warning(
                f"IPC review artifact serialization failed for {artifact.pr_id}: {error}"
            )
            return
        self._archive(message, artifact)
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(self._TIMEOUT_SECONDS)
                connection.connect(str(self._socket_path))
                connection.sendall(message)
        except OSError:
            self._logger.warning(
                f"IPC review artifact delivery failed for {artifact.pr_id} "
                f"at {self._socket_path}"
            )

    def _archive(
        self, message: bytes, artifact: PublishedReviewArtifact,
    ) -> None:
        """Persist the exact IPC envelope without affecting socket delivery."""
        archive_dir = self._archive_dir
        if archive_dir is None:
            return
        repository = re.sub(r"[^A-Za-z0-9_-]", "_", artifact.pr_id.repository)
        archive_path = archive_dir / repository / f"{artifact.pr_id.number}.jsonl"
        try:
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            with archive_path.open("ab") as archive:
                archive.write(message)
        except OSError as error:
            self._logger.warning(
                f"IPC review artifact archive failed for {artifact.pr_id} "
                f"at {archive_path}: {error}"
            )
