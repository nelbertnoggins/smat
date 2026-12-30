# Stage 11.1 — Autonomous workspace tools

Give the team an outcome and configure authority **once**, not a workflow. The
same tools are available to every peer. Nobody has to be the lead, the tester
or the integrator. Native Copilot subagents remain disabled. The controller
checks permissions, versions and resource limits; peers choose commands,
dependencies, branches and whether to recruit.

**Status:** the shared-draft and isolated-command mechanics are implemented.
The [model-driven exit criterion](plan.md#exit-criterion) is still open. The
[paper](https://arxiv.org/html/2612.34628v1#A1) is the behavioral reference,
not a specification of this runner or its permissions.

## Configure a task

Follow the [launcher setup](stage-11-launcher-skill.md) with a fresh application
image. Without a runner you can still share, edit, diff and integrate work.
To enable commands, build the separate **trusted** toolchain image on the host.
The build downloads packages. Do not build this image from a peer's changes,
include secrets or add volumes. Run the broker after `smat up`:

```sh
docker build -t smat-runner:1 smat/runner
smat runner
```

Leave this second terminal running or supervise that host process separately.
It's not a Copilot session. Restart the broker after restarting the app. No
host socket mount, shared Docker volume or daemon port is required. Execution
fails closed if the broker is absent or the pinned image changes. Rebuild the
image and restart the broker **between** tasks to change toolchains.

Example `$SMAT_HOME/config.toml` (provider and model remain your choices):

```toml
access = "edit"
layout = "shared"
execution = "isolated"
network = "offline"
approval = "never"
seconds = 900
initial = 1
concurrent = 3
cumulative = 5
```

| Setting / flag | Meaning |
| --- | --- |
| `access` / `--access` | The launcher defaults to `review` for all tasks. Explicit `review` denies edits, saves, integration and job captures, even with execution. GitHub PRs are review-only. |
| `layout` / `--layout` | `shared` (default) or `mine` selects the initial view, **not** an exclusive branch policy. Peers can switch per call. |
| `execution` / `--execution` | `none` (default) or `isolated`. Even review can test a throwaway copy. `edit` alone grants no shell. |
| `network` / `--network` | `offline` (default) or `public` for peer-selected, credential-free public HTTPS documents via `lookup`. Never connects the shell. |
| `approval` / `--approval` | `never` still allows a **local** proposed PR. `manual` makes eligible GitHub actions available for separate operator approval. Neither allows a peer to publish remotely. |
| `seconds` / `--seconds` | Run deadline 1–3,600 seconds for process runs, default 120. A job cannot extend the run. Isolated evaluation keeps its 300-second ceiling. |

Defaults apply to the CLI and `/smat` submissions. The CLI prints grants
before launching. Flags override defaults on that submission, not on the
next continuation. `network=offline` disables **peer-selected** lookups;
operator-selected `--web` / `--github` snapshots, GitHub approval actions and
networked model providers are separate. `public` permits outbound requests,
including agent-selected hostnames and paths: do not enable it on private
inputs unless you accept potential disclosure. There is no authenticated CI
or private web browsing tool. For fully offline checks use fixed inputs, an
internal application network and the scripted provider.

With an explicitly authorized model and issue, for example:

```sh
smat start --github https://github.com/OWNER/REPO/issues/123 \
  'Implement issue #123, verify the changes and prepare a pull request.'
smat summary RUN_ID
smat review RUN_ID    # after stop, local only
smat continue --continue-from RUN_ID --access review --execution none 'Review the result statically.'
```

Use a non-repository mount for GitHub tasks. An edit continuation of an
issue can explicitly `--refresh-base` to fetch the same repository and branch
for the same actor. Only a verifiable fast-forward within the bounded history
is accepted. The pinned base **of the new run** changes; integration does not.
Peers can `integrate` the new base commit directly and resolve conflicts.
Review refuses a proposal until that base is included. PRs can't be refreshed
this way, and an approval never carries across runs.

## What peers can do

- **`view`** lists paths, reads a file, searches literally or shows a diff
  against the draft base, with paging. `shared` is one task-owned file tree,
  not a shared Copilot session. `mine` follows your branch; `integration` is
  the accepted tree. `files` still reads original or committed inputs.
- **`amend`** takes a version from `view` plus one or more file writes,
  unique substring replacements, renames or deletions. Stale writes fail
  with `VERSION_CONFLICT`. Re-read the diff and coordinate, rather than
  forcing a retry. The board records intent, not exclusive ownership.
- **`execute`** starts a background shell on an immutable snapshot of any
  of those trees, optionally from a subdirectory. A peer can test someone
  else's uncommitted changes. A command can run multiple tools, install
  dependencies from task inputs, build and run tests. The supplied Linux
  image includes Python, Git, ripgrep, make and C/C++ compilers. No registry
  or package download is available in a job. Use `job` to poll, read a
  teammate's results or cancel your own active command. Completion queues
  an inbox event; a timed `wait` still needs its ordinary wake or timer.
- **`capture`** is opt-in for edit jobs. `view(job=…, diff=true)` shows
  the output delta. `amend(job=…, version=…)` adopts the whole result only
  on matching input content. Write build scratch to `/tmp` outside the task
  tree; captures include untracked and ignored files. A failed test does
  not silently publish a half-written tree. No capture means discard.
- **`save`** commits a draft on the peer's branch. Use `integrate` to
  merge it. `base_on`, `commit` and `integrate` remain available for
  [dependent work and conflict resolution](stage-9-task-workspaces.md#git-workflow).
  Native Git in a job has a disposable working branch, `base`, `integration`
  and committed `peer/…` refs. Shells can inspect history, branch, merge or
  resolve conflicts locally. Only validated **files**, never `.git`, refs,
  configuration, credentials or hooks, can come back. Durable commits and
  merges go through the controller. History starts shallow; a native merge
  in a job doesn't create a durable merge parent.
- **`report` / `publish`** convey conclusions, remaining limitations and
  reports such as `PR.md`. `smat review` shows the integrated patch, local
  proposed title and body when applicable, peer verification reports, and
  command receipts. The separate [GitHub publication gate](stage-10-github-workflows.md)
  never treats these reports as permissions. Command receipts record the
  **starting** commit and tree, cwd, command, exit status and elapsed time
  on completion. A matching tree is evidence of identical file content,
  not proof the script tested it, that it didn't change its copy, or that
  coverage is sufficient. Inspect the commands and peer reports.

## Boundaries and recovery

Shared drafts are persistent Git trees addressed by SQL pointers, including
for non-Git inputs. They are **not** one live POSIX directory shared by
arbitrary processes. Jobs get private materializations; they do not see later
edits mid-command or expose live services across jobs. Versioned writes and
integration preserve dirty or independently saved work. Shared drafts survive
continuation; private work remains with the previous run. Keep the task home
and database together. Do not prune the task object store. Local Git imports
only committed HEAD, never the operator index, untracked files or remotes.
Use a small, dedicated ordinary directory for non-Git inputs; all files in it
are granted, including hidden files. Ordinary directory imports reject links
and special files. Only explicit versioned report output writes to `/work`.

The signed-in application cannot safely run arbitrary repository commands
itself. Copilot starts in an empty private session directory. The host broker
relays requests over `docker exec` stdio, with no Docker socket in the app or
job. Each job gets a fresh non-root, network-disabled container with a
read-only root, no host mounts or capabilities, no-new-privileges, 192 MiB
scratch, 512 MiB RAM, one CPU and 96 processes. The app's database, sessions,
login home and environment are not job inputs. This assumes a trusted app,
host, Docker daemon and runner image; it isn't VM isolation. There is no
fallback to a signed-in shell. Keep secrets out of task inputs, commands,
output and reports. The broker is a new explicit host dependency only when
execution is enabled.

Limits: 10,000 files / 16 MiB content per editable or executable snapshot,
48 MiB encoded transfer including Git history, no submodules, no new symlinks,
16 KiB combined job output, 1–300 seconds per command, two concurrent jobs per
broker, 128 per run. There is no total task disk quota. Job IDs are durable
and replay-safe. Owner retirement does not kill a team build. Pause, stop and
recovery mark outstanding jobs interrupted; client disconnect tears down the
container, with a 345-second PID 1 fallback if the broker dies. Check receipts
before explicitly rerunning. No automatic retries or unverified success.

## Verification and remaining exit test

Build the runner above. With the [disposable test database](../../README.md#run-the-compatibility-checks)
configured, run `SMAT_TEST_MYSQL=1 SMAT_TEST_RUNNER=1 python -m unittest discover -s tests -p test_bench.py -v`.
`SMAT_TEST_RUNNER=1 python -m probes.harness.process_test --launcher` exercises
the app-to-broker relay, defaults and a stricter continuation using disposable
resources. Both checks are offline and use no paid inference.

The fixture reproduced a C test failure, verified another peer's uncommitted
repair and checked the integrated tree. Additional tests cover stale writes,
overlapping branches, restart, refreshed bases, denied captures, bounded
output, timeout and cancellation. This short build fit 120 seconds; it says
nothing about a large build or model latency.

Use the [live testing guide](live-testing.md) for preflight, submission and
private evidence collection. Evaluate [mid-turn messages](stage-8-process-supervision.md#mid-turn-messages)
by what peers do next, not just by the time of the final acknowledgements.
Keep [follow-up trials](live-testing.md#follow-up-experiments) separate from
[the one-starting-peer criterion](plan.md#exit-criterion): a two-peer
continuation with a prepared upstream conflict can test resolution, but
cannot establish spontaneous recruitment or all the required behaviors in
one unassisted run.
