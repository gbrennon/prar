import json
import socket
import tempfile
from pathlib import Path

from pr_auto_reviewer.application.dtos.published_review_artifact import (
    PublishedReviewArtifact,
)
from pr_auto_reviewer.application.dtos.published_review_artifact_codec import (
    PublishedReviewArtifactCodec,
)
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId
from pr_auto_reviewer.infrastructure.ipc.unix_socket_review_artifact_sink import (
    UnixSocketReviewArtifactSink,
)
from tests.fakes.fake_logger import FakeLogger


class TestUnixSocketReviewArtifactSink:
    def test_sends_one_codec_payload_line(self, tmp_path: Path) -> None:
        socket_path = Path(tempfile.mkdtemp(prefix="prar-", dir="/tmp")) / "review.sock"
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(socket_path))
        server.listen(1)
        artifact = PublishedReviewArtifact(
            pr_id=PullRequestId("owner/name", 7),
            body="Rendered body",
            publication_kind="formal_review",
            event="APPROVE",
        )

        UnixSocketReviewArtifactSink(socket_path, FakeLogger()).publish(artifact)

        connection, _ = server.accept()
        with connection:
            payload = connection.recv(4096)
        server.close()
        socket_path.unlink()
        socket_path.parent.rmdir()
        restored = PublishedReviewArtifactCodec.from_payload(
            json.loads(payload.decode().strip())
        )
        assert restored == artifact

    def test_persists_the_exact_codec_payload_line(
        self, tmp_path: Path,
    ) -> None:
        archive_dir = tmp_path / "ipc"
        archive_path = archive_dir / "owner_name" / "7.jsonl"
        artifact = PublishedReviewArtifact(
            pr_id=PullRequestId("owner/name", 7),
            body="Rendered body",
            publication_kind="formal_review",
            event="APPROVE",
        )

        UnixSocketReviewArtifactSink(
            tmp_path / "missing.sock",
            FakeLogger(),
            archive_dir=archive_dir,
        ).publish(artifact)

        lines = archive_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1
        assert json.loads(lines[0]) == PublishedReviewArtifactCodec.to_payload(artifact)

    def test_unavailable_socket_is_best_effort(
        self, tmp_path: Path, caplog,
    ) -> None:
        artifact = PublishedReviewArtifact(
            pr_id=PullRequestId("owner/name", 7),
            body="Rendered body",
            publication_kind="comment",
        )

        logger = FakeLogger()
        UnixSocketReviewArtifactSink(
            tmp_path / "missing.sock", logger,
        ).publish(artifact)

        assert logger.calls[0][0] == "warning"
        assert "missing.sock" in logger.calls[0][1]
        assert "owner/name#7" in logger.calls[0][1]
