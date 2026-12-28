"""Presentation command for displaying locally delivered review artifacts."""

from __future__ import annotations

import json
import logging
import socket
import stat
import sys
from pathlib import Path
from typing import TextIO

from pr_auto_reviewer.application.dtos.published_review_artifact_codec import (
    PublishedReviewArtifactCodec,
)
from pr_auto_reviewer.infrastructure.git_platform.multi_platform._parse_platform_prefix import (
    split_repository_prefix,
)

logger = logging.getLogger(__name__)


class ReviewListener:
    """Listen for review artifacts and print matching pull requests."""

    _BACKLOG = 5
    _BUFFER_SIZE = 4096

    def __init__(
        self,
        socket_path: Path,
        repository: str,
        pull_request_number: int,
        output: TextIO = sys.stdout,
    ) -> None:
        self._socket_path = socket_path
        self._repository_identity = split_repository_prefix(repository)
        self._pull_request_number = pull_request_number
        self._output = output

    def run(self) -> None:
        """Serve review artifacts until interrupted by the operator."""
        self._prepare_socket_path()
        self._socket_path.parent.mkdir(parents=True, exist_ok=True)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        owns_socket = False
        try:
            listener.bind(str(self._socket_path))
            listener.listen(self._BACKLOG)
            owns_socket = True
            while True:
                connection, _ = listener.accept()
                with connection:
                    line = self._read_line(connection)
                if line is not None:
                    self._handle_line(line)
        except KeyboardInterrupt:
            return
        finally:
            listener.close()
            if owns_socket and self._socket_path.exists():
                self._socket_path.unlink()

    def _prepare_socket_path(self) -> None:
        """Remove an old socket and reject a regular file at the path."""
        if not self._socket_path.exists():
            return
        if not stat.S_ISSOCK(self._socket_path.stat().st_mode):
            raise ValueError(f"Refusing to replace non-socket path: {self._socket_path}")
        self._socket_path.unlink()

    def _read_line(self, connection: socket.socket) -> bytes | None:
        """Read one newline-terminated message from a client connection."""
        chunks: list[bytes] = []
        while True:
            chunk = connection.recv(self._BUFFER_SIZE)
            if not chunk:
                return None
            chunks.append(chunk)
            if b"\n" in chunk:
                return b"".join(chunks).split(b"\n", 1)[0]

    def _handle_line(self, line: bytes) -> None:
        """Decode and display one valid matching artifact."""
        try:
            payload = json.loads(line.decode("utf-8"))
            if not isinstance(payload, dict):
                logger.warning(
                    "Ignoring malformed review artifact: message must be an object",
                )
                return
            artifact = PublishedReviewArtifactCodec.from_payload(
                payload,
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("Ignoring malformed review artifact: %s", exc)
            return
        artifact_repository_identity = split_repository_prefix(
            artifact.pr_id.repository,
        )
        if (
            artifact_repository_identity != self._repository_identity
            or artifact.pr_id.number != self._pull_request_number
        ):
            return
        print(
            f"New review landed for {self._repository_identity[1]}#{self._pull_request_number}",
            file=self._output,
        )
        print(artifact.body, file=self._output)
        self._output.flush()
