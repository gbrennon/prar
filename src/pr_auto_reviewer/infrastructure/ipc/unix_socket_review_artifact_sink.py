"""Best-effort Unix-domain socket delivery for published review artifacts."""

from __future__ import annotations

import json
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

    def __init__(self, socket_path: Path, logger: LoggerPort) -> None:
        self._socket_path = socket_path
        self._logger = logger

    def publish(self, artifact: PublishedReviewArtifact) -> None:
        """Send one newline-delimited artifact envelope when possible."""
        payload = PublishedReviewArtifactCodec.to_payload(artifact)
        message = f"{json.dumps(payload, separators=(',', ':'))}\n".encode()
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
