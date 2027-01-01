# Review IPC Listener

The review IPC path mirrors every review body that a configured publisher
successfully emits to a local Unix-domain socket. It is additive: GitHub,
Forgejo, terminal, and file output remain the primary publication paths.

## Start the listener

```bash
prar review listen --repo owner/name --pr 7
```

Override the socket path when needed:

```bash
prar review listen \
  --repo owner/name \
  --pr 7 \
  --socket /tmp/prar-review.sock
```

The default path is:

```text
$XDG_STATE_HOME/prar/review.sock
```

When `XDG_STATE_HOME` is unset, this resolves to
`~/.local/state/prar/review.sock`.

`review listen` is notification-only. It does not bootstrap platform clients,
load credentials, post comments, merge pull requests, or execute commands.

## Delivery contract

Each emitted artifact becomes one newline-delimited JSON object:

```json
{
  "type": "review_published",
  "repository": "owner/name",
  "pull_request": 7,
  "publication_kind": "formal_review",
  "event": "APPROVE",
  "body": "<exact rendered review body>"
}
```

`body` is the human-readable body rendered by the publisher. It is not a
reconstructed `CodeReview` JSON document.

PRAR also appends each emitted envelope to an IPC archive under:

```text
$XDG_STATE_HOME/prar/ipc-artifacts/<safe-repository>/<pull-request>.jsonl
```

`<safe-repository>` replaces every character outside ASCII letters, digits,
`_`, and `-` with `_`. The archive stores the
exact newline-delimited JSON envelope sent to the socket, including formal
reviews, comments, and terminal artifacts. It does not read or reconstruct web
comments.

| `publication_kind` | Emitted for | `event` |
|---|---|---|
| `formal_review` | Successful GitHub/Forgejo formal review | Required event string |
| `comment` | Secondary, fallback, or command-response comment | `null` |
| `terminal` | Terminal publisher output | `null` |

The composite publisher restores the original repository identity, including
`github:` or `forgejo:` prefixes, before the artifact reaches IPC. The listener
normalizes both the command argument and artifact with the same platform-prefix
parser, so `owner/name` means the default Forgejo identity and a GitHub artifact
does not match it. Use `github:owner/name` or `forgejo:owner/name` when the
platform must be explicit.

## Listener behavior

The listener:

- creates its parent directory;
- replaces an existing Unix socket at the selected path;
- refuses to delete or replace a regular file;
- reads one newline-terminated message per client connection;
- filters by both repository and pull-request number;
- ignores malformed JSON, invalid envelopes, unrelated PRs, and disconnects
  before a newline;
- prints matching artifacts as:

```text
New review landed for owner/name#7
<exact rendered body>
```

On interruption, it closes the socket and removes only the socket it created.

## Publication ordering and failure handling

Platform, terminal, or command-response publication completes before IPC
delivery is attempted. The listener therefore reports only bot-authored PR
updates emitted by the review publisher or by command processing; it does not
report arbitrary socket traffic or read-only CLI output.
An absent, refused, reset, broken, or timed-out socket is best effort: the sink
logs the socket path and PR identity and returns without changing the review's
publication result.

This means a listener can be started after a review has already been published,
but it will only receive artifacts emitted after it connects. Restart the
review when a new notification is required.

## Review-and-fix loop

Use the listener as a local review gate:

1. Start `prar review listen --repo owner/name --pr 7` for the target repository and PR.
2. Run `prar review run --repo owner/name --pr 7` or the requested development task.
3. Wait for the rendered review body to land in the listener.
4. Reason about every finding against the current repository and requested
   scope. If the rendered body does not include stable item IDs, use
   `prar review items --repo owner/name --pr 7` before posting commands.
5. Fix valid in-scope findings, run the relevant checks, and publish again.
6. For valid findings outside the current repository/PR scope, post the
   supported `create issue <ids>` command on the PR to defer them as tracked
   follow-up work.
7. For incorrect, duplicate, or intentionally rejected findings, post
   `dismiss <ids>` on the PR.
8. Run `prar review commands --repo owner/name --pr 7` to process those PR commands,
   verify the resulting item state, then wait for the next review artifact.
   A single publication can produce multiple artifacts (formal review plus
   comments); inspect every matching artifact before deciding the review is
   complete.
9. Continue listening after all findings are terminal while the PR remains open.
   Use the repository's forge tooling to poll PR state and current-head CI.
10. When the forge confirms the PR is merged, track merge-commit checks until
    they are terminal, then stop the listener. Apply the repository's bounded
    rerun policy to persistent failures.

There is no separate `postpone` command. `create issue <ids>` is the supported
way to defer an out-of-scope finding while preserving its identity and context.

## Verification checklist

Run the focused IPC and publisher tests, then the repository gates:

```bash
uv run pytest -p no:libtmux.pytest_plugin \
  tests/pr_auto_reviewer/application/dtos/test_published_review_artifact.py \
  tests/pr_auto_reviewer/application/services/test_review_publication.py \
  tests/pr_auto_reviewer/infrastructure/ipc/test_unix_socket_review_artifact_sink.py \
  tests/pr_auto_reviewer/presentation/ipc/test_review_listener.py \
  tests/pr_auto_reviewer/presentation/ipc/test_review_listener_integration.py \
  tests/pr_auto_reviewer/presentation/cli/test_cli_main.py -q --no-cov

uv run ruff check \
  src/pr_auto_reviewer/application \
  src/pr_auto_reviewer/infrastructure \
  src/pr_auto_reviewer/presentation \
  tests/pr_auto_reviewer
```

For a credential-free smoke test, use the terminal publisher and confirm that
the listener prints the exact returned artifact body. Stop the listener and
repeat; platform publication must still succeed while the sink logs one
warning for the missing socket.
