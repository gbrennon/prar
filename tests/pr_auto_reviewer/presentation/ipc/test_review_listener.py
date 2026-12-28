import json
import signal
import socket
import subprocess
import sys
import tempfile
import time
from io import StringIO
from pathlib import Path

import pytest

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)
from pr_auto_reviewer.application.dtos.published_review_artifact_codec import (
    PublishedReviewArtifactCodec,
)
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId
from pr_auto_reviewer.presentation.ipc.review_listener import ReviewListener


class TestReviewListener:
    def _start_listener(
        self, socket_path: Path, repository: str, pull_request_number: int,
    ) -> subprocess.Popen[str]:
        script = (
            "from pathlib import Path; "
            "import sys; "
            "from pr_auto_reviewer.presentation.ipc.review_listener import ReviewListener; "
            "ReviewListener(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])).run()"
        )
        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                script,
                str(socket_path),
                repository,
                str(pull_request_number),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(100):
            if socket_path.exists():
                return process
            time.sleep(0.01)
        process.kill()
        raise AssertionError("listener did not create its socket")

    def _send(self, socket_path: Path, payload: bytes) -> None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.connect(str(socket_path))
            connection.sendall(payload)

    @staticmethod
    def _json_line(artifact: PublishedReviewArtifact) -> bytes:
        return (
            json.dumps(PublishedReviewArtifactCodec.to_payload(artifact)).encode()
            + b"\n"
        )

    def test_prints_matching_artifact_and_ignores_other_messages(self) -> None:
        socket_path = Path(tempfile.mkdtemp(prefix="prar-listen-", dir="/tmp")) / "review.sock"
        process = self._start_listener(socket_path, "owner/name", 7)
        matching = PublishedReviewArtifact(
            PullRequestId("owner/name", 7), "Matching body", "formal_review", "APPROVE",
        )
        other = PublishedReviewArtifact(
            PullRequestId("owner/name", 8), "Other body", "comment",
        )

        self._send(socket_path, b"not-json\n")
        self._send(socket_path, b"partial")
        self._send(socket_path, self._json_line(other))
        self._send(socket_path, self._json_line(matching))
        time.sleep(0.1)
        process.send_signal(signal.SIGINT)
        stdout, _ = process.communicate(timeout=3)
        socket_path.parent.rmdir()

        assert stdout == "New review landed for owner/name#7\nMatching body\n"
        assert not socket_path.exists()

    def test_rejects_regular_file_socket_path(self, tmp_path: Path) -> None:
        socket_path = tmp_path / "review.sock"
        socket_path.write_text("not a socket")

        with pytest.raises(ValueError, match="non-socket path"):
            ReviewListener(socket_path, "owner/name", 7, StringIO()).run()
    def test_matches_platform_qualified_artifact_for_unqualified_repository(
        self,
    ) -> None:
        socket_path = Path(tempfile.mkdtemp(prefix="prar-listen-", dir="/tmp")) / "review.sock"
        process = self._start_listener(socket_path, "owner/name", 7)
        artifact = PublishedReviewArtifact(
            PullRequestId("forgejo:owner/name", 7),
            "Platform-qualified body",
            "formal_review",
            "APPROVE",
        )
        other_platform = PublishedReviewArtifact(
            PullRequestId("github:owner/name", 7),
            "Wrong platform body",
            "formal_review",
            "APPROVE",
        )

        self._send(socket_path, self._json_line(other_platform))
        self._send(socket_path, self._json_line(artifact))
        time.sleep(0.1)
        process.send_signal(signal.SIGINT)
        stdout, _ = process.communicate(timeout=3)
        socket_path.parent.rmdir()

        assert stdout == (
            "New review landed for owner/name#7\n"
            "Platform-qualified body\n"
        )
        assert not socket_path.exists()
