import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from pr_auto_reviewer.domain.value_objects.code_review import CodeReview
from pr_auto_reviewer.domain.value_objects.pull_request_id import PullRequestId
from pr_auto_reviewer.domain.value_objects.review_verdict import ReviewVerdict
from pr_auto_reviewer.infrastructure.ipc.unix_socket_review_artifact_sink import (
    UnixSocketReviewArtifactSink,
)
from pr_auto_reviewer.infrastructure.review_publishers.terminal_review_publisher_adapter import (
    TerminalReviewPublisherAdapter,
)
from tests.fakes.fake_logger import FakeLogger
from tests.fakes.fake_review_body_renderer_factory import FakeReviewBodyRendererFactory


class TestReviewListenerIntegration:
    def test_publisher_sink_listener_delivers_rendered_body(self) -> None:
        directory = Path(tempfile.mkdtemp(prefix="prar-e2e-", dir="/tmp"))
        socket_path = directory / "review.sock"
        output_path = directory / "terminal.txt"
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
                "owner/name",
                "7",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(100):
            if socket_path.exists():
                break
            time.sleep(0.01)
        pr_id = PullRequestId("owner/name", 7)
        review = CodeReview(
            verdict=ReviewVerdict.APPROVED,
            reason="reason",
            summary="summary",
            items=[],
            model_used="model",
        )
        artifacts = TerminalReviewPublisherAdapter(
            FakeReviewBodyRendererFactory.make(),
            str(output_path),
        ).publish(pr_id, review)
        UnixSocketReviewArtifactSink(socket_path, FakeLogger()).publish(artifacts[0])
        time.sleep(0.1)
        process.send_signal(signal.SIGINT)
        stdout, _ = process.communicate(timeout=3)
        directory.joinpath("terminal.txt").unlink()
        directory.rmdir()

        assert stdout == f"New review landed for owner/name#7\n{artifacts[0].body}\n"
        assert not socket_path.exists()
