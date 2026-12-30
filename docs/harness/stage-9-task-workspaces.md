# Stage 9: task workspaces, reports and Git integration

[Plan](plan.md#stage-9--workspaces-artifacts-and-task-continuation) · [Process setup and limits](stage-8-process-supervision.md) · [Offline exercise](../../probes/harness/task_scenario.py)

A **task** keeps an objective, workspace, current shared notes and published
work. A **run** has its own goal, team, sessions, inboxes, provider, deadline,
limits and permissions. The task ID is the first run ID. A task has one linear
sequence of runs, not concurrent branches of the same team.

## In-container use

Use the [Stage 8 environment](stage-8-process-supervision.md#using-the-foreground-interface)
with the current image, its immutable `SMAT_IMAGE_ID`, a private MySQL service,
a dedicated `/smat-home` and the selected `/work` mount. Use **trusted data**;
this is not isolation between peers. Finish pre-Stage 9 process runs with
their original image before `python -m smat migrate`. Migration 008 adds task
state and allows a carried note to have no local author. Old exports remain
readable but runs without a recorded workspace cannot be adopted or continued.

```sh
# On an ordinary directory. The scripted provider only checks board access.
python -m smat run --runtime process --provider scripted --goal 'Check setup'
python -m smat export RUN_ID

# Start a fresh team from the latest stopped run. Set limits anew.
python -m smat run --runtime process --provider scripted --continue-from RUN_ID \
  --goal 'Recheck setup' --concurrent 2 --cumulative 3

# Instead, after a crash: restore the existing run, not a new team.
python -m smat recover RUN_ID --provider scripted
```

Use the exact original provider and image for recovery. For a paused run,
issue `python -m smat resume RUN_ID` in the same environment. `--continue-from`
rejects a running, paused or already continued run. It requires a new goal and
uses the new invocation's limits and provider options. The original objective
is quoted as context. No prior session, conversation, inbox, private message,
pending wake, claim, lease, read subscription or approval is inherited. Published
content is intentionally shared; don't put private information in it.

The [direct subscription route](stage-8-process-supervision.md#provider-and-delivery-limits)
remains experimental. Neither `scripted` nor the exercises below contact an
external model. The examples are not a general-purpose model, an installed
`/smat` skill or a GitHub integration. For remote tasks see
[Stage 10 web and GitHub workflows](stage-10-github-workflows.md).

## Select a workspace

| `run` option | What peers see via `files` | Where work goes |
| --- | --- | --- |
| `--workspace directory` | Current ordinary files in `/work`, not a snapshot. | Per-member scratch under the task home. Explicit reports stay there unless output is granted. |
| `--workspace output` | Nothing from `/work`; use it as an output destination, e.g. for a future remote task. | Same as directory mode. No remote lookup, clone or fetch from the internet. |
| `--workspace git` | The recorded commit, then the peer's committed files or the task integration tree. | One private task clone and a branch and linked worktree per peer. No writes to the source checkout. |

The default detects a `.git` directory, otherwise an ordinary directory. A
linked host worktree with a `.git` **file** is rejected, not silently copied
as ordinary files. Mount a standalone checkout with accessible metadata instead.
Use a read-only source when possible. Git imports only the committed HEAD, not
the index, untracked files, local changes, credentials or configured remotes.
The task clone is shallow. Submodules and LFS downloads are not provisioned.

Use separate, non-overlapping mounts with stable filesystem device and inode
numbers. Before launch, SMAT records a digest of both directory identities, a
marker in the task home and, for Git, the source HEAD. Replacement, resume and
continuation require the same mounts, kind and source revision. Replacing a
mount with a different checkout of the same commit is not sufficient. A host
reboot or storage migration that changes these identifiers may prevent recovery.
This check is not content attestation. Use a stable directory for ordinary
inputs and do not edit them during a run. Never mount home credentials or
unrelated files as inputs.

## Reports and citations

- `files` lists up to 128 entries or reads a relative UTF-8 file up to 32 KiB.
  No absolute paths, `..`, `.git` components or traversal through symlinks.
  Git reads use committed objects, not the working directory.
- `publish` takes `name`, `text`, `sources` (up to 16 HTTP(S) links) and
  `expected_version` (zero for new). A stale version returns `VERSION_CONFLICT`;
  read `artifacts` with the name before revising. There are at most 64 named
  reports per task. Names are simple ASCII filenames. Each text is at most
  16,384 characters, also subject to the 128 KiB transport limit.
- `artifacts` lists current versions or returns a named report with its text,
  SHA-256 and citations. URLs are metadata, not fetched or verified. Include
  inline references in the report if the standalone file should contain them.
  `export` shows the latest metadata **as of that run**, not the report body.
- `--allow-output` grants this run permission to also write new publications to
  a writable non-repository `/work`. It is never implied by a writable mount,
  `--workspace output`, or a previous run's grant. It cannot be used on Git.
  Files are named `smat-TASK_ID-vVERSION-NAME`. An existing conflicting file
  is not replaced. Storage must support hard links within each destination.

```text
/smat-home/tasks/TASK_ID/
  identity
  members/MEMBER_ID/        scratch or linked Git worktree
  reports/                  immutable report versions
  repository.git/           Git tasks only: integration, peer/MEMBER_ID refs
```

Session receipts, wait markers and process locks remain run-specific. Keep
the database and both volumes together. Do not move individual worktrees.

## Git workflow

In edit mode, peers can work independently at the run's starting commit or
stack dependent work. For example, A commits a parser change and shares the
commit ID with B. Before making any commits, B calls `base_on` with that
`commit` to write tests against A's change without waiting for integration.
This fast-forwards only B's clean branch to a current same-run peer tip or
the integration tip. No other branch moves. Later changes by A aren't pulled
in automatically. Integrating B's work also includes its ancestors.

Use `files` to obtain the current head, `commit` to write up to eight complete
UTF-8 files with `expected_head` and `message`, then `integrate` with your own
`commit` ID. Git computes merges in the task clone, never the operator's checkout.

On `MERGE_CONFLICT`, both versions remain intact. The response identifies
`paths`, `total` and `expected_integration`. Read each file on your branch and
with `integration: true`, coordinate with peers, then retry `integrate` with the
same `commit`, the returned `expected_integration`, and `resolutions` (one
`{path, text}` per conflict, complete file contents). The controller rejects
stale heads and unrelated or missing paths, preserving Git's clean merges.
Recheck both sides on `VERSION_CONFLICT`. Only up to eight regular, matching-mode
text files within tool limits can be resolved at once. Leave unsupported
conflicts for review. Retirement never deletes unintegrated work.
A completed turn is not evidence that everything merged or tests passed.

Use `export` to inspect `task.source_revision`, `task.integrated`, per-member
paths and tips, and conflict events. To review the local result inside the
container, substitute the task ID and original source revision:

```sh
repo=/smat-home/tasks/TASK_ID/repository.git
git --git-dir="$repo" branch -v
git --git-dir="$repo" diff SOURCE_REVISION integration
```

Continuation starts new worktrees at the prior integrated tip. It doesn't merge
unfinished branches automatically. No shell execution, remote push, branch
publication or repository test runner is enabled by these tools.

## Consistency and recovery

- A task filesystem lock serializes worktree creation and workspace tools. Git
  objects are prepared outside SQL row locks. A fresh lease check precedes the
  transaction committing a tip or report together with its mutation receipt.
  An identical retried call returns that receipt. Files and refs are derived
  from committed state on success, cold recovery and final cleanup.
- `PROJECTION_PENDING` means SQL accepted the work but materialization failed.
  Inspect the mount and disk space; preserve any conflicting files elsewhere.
  Don't publish a second version to fix the first. For an interrupted or
  stopping run, use `recover` after addressing the cause. Missing Git objects,
  damaged worktrees and stale Git lock files may need operator repair. This
  does not guarantee atomic recovery from storage loss or a host power failure.
- Continuation copies only visible non-claim notes with stable IDs and versions.
  Their author is null in the new run; historical attribution and revisions
  stay in their original runs. A process peer that retrieved a note via
  `search` gets one `board_changed` inbox event on the next explicit edit or
  delete by another peer. It contains ID, operation and version, not stale text.
  Search again to refresh and re-subscribe. It does not wake a waiting peer.

## Reproduce the exit checks

```sh
python3 -m probes.harness.build
python3 -m probes.harness.process_test --tasks
```

The [launcher](../../probes/harness/process_test.py) uses fresh Docker volumes,
a disposable MySQL service and an internal network. On Linux ARM64 with
Copilot CLI 1.0.129 and scripted model decisions:

1. One session read an ordinary input, revised a note, claimed work and
   published a cited report. A second container continued the task with a new
   identity and session, saw only the current note and citation, and revised
   the report without writing to `/work` under the old grant.
2. Three sessions worked against a read-only source with staged and unstaged
   changes. Two independent edits merged. The application was killed after
   the third peer committed. Its original session and branch returned, the
   repeated commit used its receipt, and the peer saw `MERGE_CONFLICT`.
   The integration tree, competing branch and untouched checkout were checked.

[Focused tests](../../tests/test_tasks.py) also interrupt materialization after
SQL commit, race continuations, reject changed mounts, check invalidations and
verify lease fencing between preparation and commit.
