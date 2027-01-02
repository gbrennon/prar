from __future__ import annotations

from pr_auto_reviewer.application.dtos.responses.daemon_status_snapshot import (
    DaemonStatusSnapshot,
)
from pr_auto_reviewer.domain.value_objects.active_review_progress import (
    ActiveReviewProgress,
)
from pr_auto_reviewer.domain.value_objects.daemon_runtime_status import (
    DaemonRuntimeStatus,
)
from pr_auto_reviewer.domain.value_objects.daemon_state import DaemonState


class StatusTextFormatter:
    """Render a daemon status snapshot as plain terminal text."""

    def format(self, snapshot: DaemonStatusSnapshot) -> str:
        """Return the human-readable status summary for a snapshot."""
        status = snapshot.runtime_status
        if status is None:
            return self._format_unknown()
        if not snapshot.daemon_alive:
            return self._format_stopped(status)
        sections = [
            self._format_header(status),
            self._format_state_body(status),
        ]
        if status.last_error:
            sections.append(f"Last Error: {status.last_error}")
        return "\n\n".join(sections)

    def _format_unknown(self) -> str:
        return (
            "PR Auto-Reviewer Status\n"
            "=======================\n"
            "Daemon: STOPPED (no status file found)"
        )

    def _format_stopped(self, status: DaemonRuntimeStatus) -> str:
        return (
            "PR Auto-Reviewer Status\n"
            "=======================\n"
            f"Daemon: STOPPED (PID {status.pid} is not running)\n"
            f"Last active state: {status.state.value.upper()} (cycle {status.current_cycle})"
        )

    def _format_header(self, status: DaemonRuntimeStatus) -> str:
        mode = "daemon" if status.daemon_mode else "one-shot"
        return (
            "PR Auto-Reviewer Status\n"
            "=======================\n"
            f"Daemon: RUNNING (PID {status.pid}) | Mode: {mode} | Cycle: {status.current_cycle}"
        )

    def _format_state_body(self, status: DaemonRuntimeStatus) -> str:
        if status.state == DaemonState.ERROR or status.last_error:
            return self._format_error_state(status)
        if status.state == DaemonState.REVIEWING and status.current_review:
            return self._format_active_review(status.current_review)
        return self._format_idle_state(status)

    def _format_error_state(self, status: DaemonRuntimeStatus) -> str:
        return self._format_poll_state(status, "ERROR / RETRYING")

    def _format_idle_state(self, status: DaemonRuntimeStatus) -> str:
        return self._format_poll_state(status, "IDLE / WAITING")

    @staticmethod
    def _format_poll_state(status: DaemonRuntimeStatus, label: str) -> str:
        next_info = f" | Next cycle at: {status.next_cycle_at}" if status.next_cycle_at else ""
        return (
            f"Status: {label}\n"
            f"Poll interval: {status.poll_interval_seconds}s{next_info}"
        )

    def _format_active_review(self, review: ActiveReviewProgress) -> str:
        phase_info = (
            f"Phase {review.phase_index}/{review.total_phases}"
            if review.total_phases
            else "In progress"
        )
        action = (
            f"{review.last_tool_call}({review.last_tool_args})"
            if review.last_tool_call
            else "initializing"
        )
        return (
            f"Status: {review.lifecycle_state.upper()} ({phase_info})\n"
            f"Active Review: {review.repository} #{review.pr_number} "
            f"— {review.pr_title} ({review.head_sha[:7]})\n"
            f"Phase: {review.phase_name} [{review.subagent_role or 'agent'}]\n"
            f"Progress: Turn {review.current_turn}/{review.max_turns} | Action: {action}\n"
            f"Activity: {review.activity_message or 'working'}"
        )

