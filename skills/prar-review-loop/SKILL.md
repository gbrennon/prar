---
name: prar-review-loop
description: >-
  Use when a pr-auto-reviewer task needs autonomous worktree, pull-request, IPC
  review, finding-triage, and merge verification
---

# PRAR Review Loop

Use prar's Unix-domain IPC listener as the review gate for autonomous repository
work. Work in an isolated worktree, open a pull request, reason about every
finding, fix all in-scope application problems, and continue until the PR is
merged with healthy post-merge checks.

## Required operating rules

- Use `using-git-worktrees` and work only in a dedicated feature worktree.
  Never edit the default branch or overwrite unrelated dirty work.
- Use `repo-maintenance` and `pr-interaction` for branch, PR, CI, command, and
  merge operations. Open or update the PR autonomously; do not wait for routine
  confirmation.
- Use the CLI IPC listener as the source of review content. Do not rely on the
  Codeberg/GitHub website to read review findings or decide whether they landed.
  The forge CLI remains necessary for PR state, comments, CI, and merge status.
- Commit exactly one focused Conventional Commit per changed file.
- Never merge while a valid blocking finding remains unresolved.

## Quick reference

| Need | Command or action |
|---|---|
| Listen | `prar review listen` for the target repo/PR |
| Run or re-run | `prar review run` for the target repo/PR |
| Inspect item IDs | `prar review items` |
| Process commands | `prar review commands` |
| Defer out of scope | Post `create issue <ids>` |
| Dismiss a finding | Post `dismiss <ids>` |

`review listen` is notification-only. It does not load credentials, call a
platform API, post comments, or merge anything. Start it before publication in
a supervised terminal or hub process and wait for its output; fixed sleeps are
not evidence that a review landed.

## Autonomous workflow

1. Establish the task scope, exclusions, target repository, PR number, and
   platform identity. Create or enter an isolated feature worktree before
   changing files. Preserve unrelated user changes in other worktrees.
2. Inspect the relevant application source, tests, docs, current diff, and prior
   review conversation files before deciding what to change. For PRAR reviews,
   inspect `~/.local/state/prar/conversations/` when a finding refers to an
   agent turn, rationale, or missing evidence.
3. Implement the requested change and tests in scope. Run the relevant checks.
   Commit one file at a time, push the feature branch, and open or update the PR
   through the forge CLI. Do not use the Codeberg/GitHub website as the review
   interface.
4. Start `review listen` before running or re-running the review. Keep the
   listener supervised and alive while the PR is open. The listener prints the
   exact rendered review body and command-response body delivered by the bot.
5. Wait for every matching artifact. Inspect formal-review, comment, terminal,
   and command-response artifacts; one publication may emit several. If IDs are
   unclear, run `prar review items` for the target PR.

## Finding reasoning contract

For every finding, write down the decision before acting:

1. Locate the cited code and read its callers, tests, configuration, and current
   diff. Reproduce the behavior or prove why it cannot occur.
2. Compare the finding with the requested scope and the actual application
   contract. Ask what is wrong in the application, not merely whether the text
   sounds plausible.
3. Classify it as valid in-scope, valid out-of-scope, false/duplicate, or
   unresolved. Do not dismiss a finding because it is inconvenient.
4. Fix valid in-scope findings, including application defects, then run focused
   checks and publish a new review. Commit each changed file separately.
5. For valid out-of-scope findings, post one batched `create issue <ids>` command
   on the PR, run `prar review commands --repo REPO --pr N`, and verify the item
   state changed. This is postponement; there is no separate `postpone` command.
6. For false, duplicate, or intentionally rejected findings, post one batched
   `dismiss <ids>` command, process it with `review commands`, and verify the
   item became dismissed.

### Unresolved blocking findings

If a CRITICAL, MAJOR, or SECURITY finding is not resolved, do not merge or stop.
Read the cited source, indirect callers, tests, current diff, and relevant files
under `~/.local/state/prar/conversations/`. Compare the review body's evidence
with the actual application behavior and run a focused regression check. Then:

- Fix it and request a fresh review when it is valid and in scope.
- Track it with `create issue <ids>` only when it is genuinely outside scope.
- Dismiss it only with a reasoned false-positive or duplicate determination.
- If evidence is incomplete, keep investigating; uncertainty is not resolution.

## Merge loop

After each fix, command, or review, re-read the latest IPC artifacts and PR state.
When findings are terminal but the PR is still open, keep listening and use
`pr-interaction` to poll PR state and current-head CI. Continue through new
commits or late review artifacts. Do not repeat a review at the same head:
each `CHANGES_REQUESTED` cycle must produce a new commit, a verified triage
command, or a documented blocker. After two consecutive cycles with the same
unresolved finding and no new evidence, stop the loop and report the blocker
instead of spinning indefinitely.

When the forge confirms the PR is merged, track every merge-commit CI/CD check
with `pr-interaction` until it reaches a terminal state. If any check fails,
inspect its logs, fix the cause autonomously in a new feature branch and PR,
and repeat the review/CI/merge loop; do not merely report the failure. Apply
the repository's bounded rerun policy while investigating. Stop the listener
and finish only when every finding is fixed and verified, tracked, or dismissed,
the PR reports merged, and required post-merge checks are healthy. If the user
defined one task, stop there. If the user defined multiple tasks, continue
through every remaining task, using this loop for each task.

## Common mistakes

- Editing the default branch or a dirty user worktree.
- Reading review findings from the website instead of the CLI IPC listener.
- Starting the listener after `review run`, which misses the artifact.
- Stopping when findings are terminal while the PR is still open.
- Merging with an unresolved blocking finding.
- Calling a nonexistent `postpone` command instead of `create issue <ids>`.
- Posting commands without running `prar review commands` and verifying state.
- Treating a generic command-processor success message as proof of resolution.
- Treating malformed, unrelated, or partial socket messages as reviews.
- Stopping after merge before merge-commit checks reach a terminal state.
