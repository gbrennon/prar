# Status TUI

`prar daemon status` opens the live Textual terminal user interface when stdout is an interactive terminal. The dashboard reads the daemon status snapshot once per second and updates only changed table cells, preserving the table cursor during refreshes.

## Dashboard

| Key | Action |
|---|---|
| `q` | Quit the dashboard |
| `s` | Cycle sorting by platform, repository, or status |
| `r` | Refresh immediately |
| `p` | Pause or resume automatic refresh |
| `i` | Open the review conversation screen |
| `g` | Open the repositories screen |
| `c` | Open the capabilities screen |
| `l` | Open the logs screen |
| `e` | Open the settings screen |

The dashboard displays daemon state, allowed repositories, API capabilities, active review progress, errors, and the last refresh time. Redirected or non-interactive output uses the plain-text status report instead of Textual.

## Settings screen

Press `e` to open the full-screen settings editor. Press `q` or `Escape` to return to the dashboard.

On short terminals, the settings screen scrolls vertically instead of clipping the settings
list. Focus navigation automatically brings controls such as Save and Unset into the visible
viewport.

Settings values are displayed without exposing secret values. Tokens and other secret settings are write-only: they can be entered or replaced, but never read back into the interface.

The settings screen supports:

- Saving or unsetting a named setting.
- Adding a repository with separate manager and reviewer token fields.
- Removing a repository from the allow list.
- Selecting the keyboard navigation mode.

Repository token fields are masked and are never included in rendered settings output.

## Active review conversation tree

The active-review screen opens with the conversation search input focused. Press `Tab` to
focus the conversation tree. The tree shows review branches, session branches, and transcript
files. Transcript labels include the actual filename and extension (for example,
`01-reviewer.md` and `02-verifier.md`) so distinct files remain identifiable.

When the conversation tree has focus:

- In Vim mode, `j`/`k` move the tree cursor to the next/previous visible node.
- In Vim mode, `h` collapses the current expanded branch, or moves to its parent when the
  branch is already collapsed.
- In Vim mode, `l` expands the current collapsed branch, or moves to its first child when
  the branch is already expanded.
- `space` toggles the current review or session branch in every navigation mode.
- `enter` selects the current transcript file and displays its contents.

Review and session branches start expanded. A branch collapsed by the user remains collapsed
after refreshes and after filtering the conversation list, including when it is filtered out
and later shown again.

## Navigation modes

The default mode is `arrows`. Set the mode from the settings screen or with:

```bash
prar config set TUI_NAVIGATION_MODE arrows
```

Supported modes apply to the active control on every screen, including the dashboard,
settings screen, and future screens pushed by the app. Focus movement follows the innermost
container's `horizontal` or `vertical` orientation and bubbles to the surrounding container
at an edge. Arrow-key behavior remains the standard Textual behavior.

Ranger-style behavior is local to the focused conversation tree.
Global focus traversal remains unchanged for other controls.

### Arrows

The standard Textual input behavior. Arrow keys move the cursor, and Tab/Shift-Tab
move focus between controls.

### Vim

- `h`/`l` move focus within horizontal containers outside the focused conversation tree.
- `j`/`k` move focus within vertical containers outside the focused conversation tree.
- Press `i` to enter insert mode.
- Press `Escape` to leave insert mode.
- Arrow keys do not move the cursor in Vim mode.
- While a `NavigationInput` is in insert mode, all ordinary text keys are inserted
  and do not move focus.

### Emacs

- `ArrowLeft`/`ArrowRight` move within horizontal containers.
- `ArrowUp`/`ArrowDown` and `Ctrl-p`/`Ctrl-n` move within vertical containers.
- `Ctrl-b`/`Ctrl-f` move by character in inputs.
- Text objects and word motions are not implemented.
- `Ctrl-p` is reserved for previous-control movement; the command palette is
  available with `Ctrl-Shift-p`.

On the review conversation screen, the review, session, and file selectors form one
horizontally navigable row. Long transcript lines remain unwrapped and can be read
with horizontal movement in Vim or Emacs navigation modes.

Press `?` to open a modal showing the active mode's bindings and orientation rules. The
mode's back key dismisses the modal without leaving the underlying screen.

## Live review progress

While the daemon reviews a pull request, the dashboard reports the repository, pull request number, phase, turn, and latest action. Progress events are written to the shared runtime status file so a separately launched TUI observes the active review without restarting the daemon.
