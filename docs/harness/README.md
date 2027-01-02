# SMAT: a self-managing team in one application container

**Experimental: [Stage 11.1 autonomous workspaces](stage-11-1-autonomous-workspaces.md) · [Stage 11 CLI and skill](stage-11-launcher-skill.md) · [Stage 10 web and GitHub workflows](stage-10-github-workflows.md) · [Stage 9 workspaces and continuation](stage-9-task-workspaces.md) · [Stage 8 process supervision](stage-8-process-supervision.md) · [Stage 7 findings](stage-7-container-probe.md).** [Implementation plan](plan.md) ·
[Agensh 1.6 findings](agensh-1.6.md) · [What runs today](../isolated/README.md)

Run the controller, supervisor, agent harnesses and tools together in **one SMAT
application container**. Mount a dedicated home at `/smat-home` and a task
directory at `/work`. Recruit a peer by starting a process, not a container.
Command execution is optional and uses a separate host broker and disposable
containers, offline by default. Neither the app nor jobs mount the Docker socket.

Start with one peer and an objective. Every member can recruit, share findings,
send a private message, wait, wake another member or retire. The user sets
limits and authorizes external actions; no central planner assigns roles. A
report, a review and a GitHub issue are all ordinary tasks. No benchmark, Git
repository or fixed team size is required.

[Shared drafts and isolated commands](stage-11-1-autonomous-workspaces.md)
let a teammate build or test uncommitted edits without touching the operator's
checkout. [Mid-turn messages](stage-8-process-supervision.md#mid-turn-messages)
let peers coordinate during tool use. See the [Stage 11.1 live result](stage-11-1-autonomous-workspaces.md#live-exit-trial)
for how one peer recruited a tester and they verified the combined change.
Compare [all nine live trials](live-trial-results.md) or use the
[live testing guide](live-testing.md) to run a fresh trial.
In [Stage 11.2](stage-11-2-software-investigation.md), a fresh team implemented
and verified one user-approved part of a reviewed design. See the
[offline preflight](stage-11-2-preflight.md) and [five live results](software-investigation-trial-results.md).
[Stage 11.3](stage-11-3-general-purpose-tasks.md)
tested non-software research, analysis and document delivery without a repository.
A fresh peer revised three inherited drafts, but neither venue run published them.
See the [fixture and offline delivery checks](stage-11-3-preflight.md) and
[live results](general-task-trial-results.md).

[Stage 11.4](stage-11-4-autonomous-task-environments.md) adds opt-in task-local
tooling. [Scripted peer checks](stage-11-4-preflight.md#peer-tools-and-broker)
cover [offline metadata filtering](stage-11-4-preflight.md#offline-metadata-inspection),
installation and offline reuse of a [real PyPI wheel](stage-11-4-preflight.md#public-pypi-control),
not autonomous package discovery. After an initial retention failure,
[streaming controls](stage-11-4-preflight.md#buffered-or-streaming) rendered a Harbor page
with MkDocs and compiled and tested a small Go module offline.
In the [live Harbor trial](stage-11-4-trial-results.md), two peers independently
verified the same integration using one shared installation. The team found
no reason to switch from approved links to the rendered candidate.
The [remaining trials](stage-11-4-trial-results.md#exit-decision) fixed a Go
regression using a third-party SDK wheel, built a Python CLI without
acquisition and delivered a [web tracker](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application).
Its independent browser checks passed, but one team probe did not reproduce.
[Why Python kept appearing](stage-11-4-technology-selection.md) separates
observed tooling advantages from untested model and harness preferences.
[Follow-up Sitekeep trials](stage-11-4-selection-results.md) compare acquisition,
neutral descriptions and a disposable Node runner. Mediated retrieval remains
opt-in and command jobs stay offline by default.
[Stage 11.4.1](stage-11-4-1-javascript.md) separates a successful React fix
from a job-limited offline npm install and independent browser verification.
[Stage 11.4.2](stage-11-4-2-native-dependencies.md#exit-decision) completed four
live trials of native package management on an outbound Docker bridge with
mediated acquisition disabled.
[Three scripted npm workflows](stage-11-4-2-preflight.md) passed outside SMAT
and replayed offline. In the [live Dispatch desk comparison](stage-11-4-2-dispatch-results.md),
one peer ran the native tests, build and Chromium checks in six jobs.
The [CSV follow-up](stage-11-4-2-feature-results.md) added one dependency,
preserved the npm-generated lock and passed 20 offline browser downloads.
Starting empty, [Kit check](stage-11-4-2-greenfield-results.md) generated a
complete lock and passed Chromium checks and two independent offline builds.
[Shiftbook](stage-11-4-2-go-results.md) verified an upgrade of two Go modules
and reproduced the library build offline.
The experimental bridge requires explicit approval at both ends.
SMAT coordinates peers; it does not replace the deployment's firewall.

[Stage 11.5](stage-11-5-autonomous-working-environment.md) proposes a connected,
persistent task workspace. Its [first trials](stage-11-5-repository-trials.md)
ask how peers discover project guidance, choose tools and organize Git changes.
[Stage 11.6](stage-11-6-public-resources-and-research.md) would reuse that
environment for research before adding SMAT-specific retrieval tools.

## Use the launcher

Follow the [Stage 11 setup and offline walkthrough](stage-11-launcher-skill.md)
to build the image and configure the dedicated home, work directory and MySQL.
Then try the decision workflow without an account:

```sh
smat init
smat up
smat start --provider scripted-decision 'Produce a local report without network access.'
smat follow RUN_ID
smat steer RUN_ID --question REPORT_ID --text 'Use Markdown'
smat summary RUN_ID
```

For live work, use a network with outbound access and sign in separately
with `smat login copilot` and, for GitHub tasks, `smat login github`. With
explicit spend approval, [configure the provider, model and defaults](stage-11-launcher-skill.md#configure-launcher-defaults)
in `$SMAT_HOME/config.toml`. Then run `smat start 'Review the README.'` or use
`smat chat --access review` and the bundled skill:

```text
/smat Summarize the README and cite sections.
```

The skill submits a task description, not the whole chat. The team keeps working after
disconnect. The operator can inspect peers, pause, steer, resume or stop a run,
and continue a task from another chat. The operator sets access and limits, not the model. Use the CLI for web inputs
and publication approvals.

## Architecture

```text
Linux host: smat launcher → start / attach / stop
  ~/.smat/ ────────────────┐     selected task directory ──┐
                           ▼                               ▼
┌─ SMAT application container ─────────────────────────────────────┐
│  /smat-home (HOME)                                /work          │
│                                                                  │
│  Operator CLI / skill → Controller: membership, board, inbox     │
│                              ↕                                   │
│                         Supervisor                               │
│                    ┌─────────┴─────────┐                         │
│              ACP dispatcher A    ACP dispatcher B    …           │
│              Copilot process A   Copilot process B               │
│              session/worktree A  session/worktree B              │
│                                                                  │
│  Member-bound MCP tools → controller     Git · gh · web tools    │
└──────────────────────────────────────────────────────────────────┘
      │ durable state                    │ outbound network
      ▼                                  ▼
  PostgreSQL companion           Model providers · GitHub · web
```

The host manages the container. SMAT manages processes **inside** it. Bundle
SMAT, its supervisor and MCP tools, supported harness binaries, Git, GitHub CLI,
Python, Node.js, CA certificates and web utilities in a versioned image. Start
with Copilot CLI. Install tools at image build time, not on each recruitment.

The supervisor launches `copilot --acp` over stdio through the existing Agent
Client Protocol dispatcher. Each member has a process group, session ID,
working directory, lease and delivery receipts. Its Model Context Protocol
(MCP) tools connect it to the board, inbox and lifecycle operations. Disable
unmanaged subagents and recursive skill launches. The controller serializes
admissions, revokes stale leases and preserves work after retirement.

A wait releases compute only after a durable checkpoint and confirmed process
exit. Wake restores the same session. On container replacement, reconcile all
members against durable state before dispatching more work. A missing session
requires recovery, never a silent new conversation.

## Files and persistence

| Host or image | Container path | Purpose |
| --- | --- | --- |
| Dedicated host directory, e.g. `~/.smat/` | `/smat-home` | Persistent configuration, sign-ins, sessions, tasks and recovery records. Set `HOME=/smat-home`. |
| Explicitly selected task directory | `/work` | Inputs and deliverables, or an existing repository. Mount read-only when the task permits. |
| Versioned image | `/opt/smat`, `/usr/local/bin` | Read-only application and tools. No embedded user credentials. |
| Temporary filesystem | `/tmp` | Disposable files, never the sole copy of a checkpoint. |

Keep harness-specific state in its supported locations under the dedicated
home, for example `.copilot/`, `.config/gh/` and `.local/share/`. Keep SMAT
configuration, receipts, logs, checkpoints and task-owned worktrees outside the
user's checkout. Treat the home as sensitive. Replacing an image must not erase
state; deleting a task must not revoke unrelated logins.

**Database:** one application container does not mean one service. Prefer
[PostgreSQL](plan.md#postgresql-as-a-replacement-for-mysql) as a separate
Compose service with its own volume or use an existing PostgreSQL server after
the port is validated. Do not embed a database daemon in the image. The current
controller still requires MySQL. SQLite with WAL is a possible truly standalone
mode only after equivalent concurrency and recovery tests.

## Authentication and model choice

Sign in **inside the container** using each tool's supported login flow. A
Copilot subscription authorizes inference; `gh` and Git access to a repository
are separate checks. Never copy the host's credential directories into the
image. Verify sign-in after replacing the container: some tools require a
keyring not available on a headless Linux system. If secure persistence is
unavailable, report it and request sign-in again.

Direct CLI inference does not require an SDK server or SMAT's OpenAI relay.
[Provider choice](plan.md#provider-choice-applies-to-every-harness) applies to
every harness. Support subscription, API-key and custom or local endpoints
where the harness allows them. Show the effective route before use; never
silently switch accounts or incur charges on a fallback provider. OpenCode is
the [first additional adapter](plan.md#stage-13--opencode-first-then-other-harness-candidates),
followed by investigation of Freehand and Pi. See the planned
[gateway and local server tests](plan.md#gateway-and-local-server-test-matrix)
for harness-specific Chat Completions and Responses API checks.

## Workspace and GitHub workflows

- **Existing repository:** treat `/work` as the source. Start from a recorded
  commit in a task-owned clone under `/smat-home/tasks/`. Create a worktree
  and branch per peer, leaving the user's index and uncommitted files alone.
  Keep the worktrees' Git metadata inside the persistent clone. Return a patch
  or an integration branch; never overwrite the original checkout implicitly.
- **Issue or PR URL:** use `gh` to read the issue, comments, PRs and CI checks.
  Review a pinned tree or integrate local changes for an issue. Stage 10
  shows the combined diff and requires separate operator approval to create a
  branch and a draft PR. Remote comments and repository test execution are not
  enabled.
- **General task:** use separate scratch directories and publish agreed reports,
  research and artifacts to `/work`. Retain source links and the task board so
  another run can continue without inheriting old leases or approvals.

## Deployment choices and limits

| Mode | Role | Boundary and trade-off |
| --- | --- | --- |
| **One application container** | Primary target for everyday trusted tasks | Explicit host mounts, shared tools and native subprocesses. Peers share a trust boundary. |
| Native host | Secondary development and Docker-free option | Same process adapter, but host files and installed tools are directly accessible to the user's processes. |
| Per-agent containers | [Existing implementation](../isolated/README.md) for evaluation and stronger separation | Network-disabled workers, separate volumes and gateway admission. More infrastructure; no subscription route today. |

The application container is a **partial boundary from the host, not a sandbox
between peers**. Use a non-root user, read-only application filesystem, explicit
writable mounts, dropped capabilities, no privilege escalation, no privileged
mode, no host network or Docker socket, and CPU, memory and process limits.
Use separate controller and worker identities where feasible. Do not mount the
host home, SSH agent or unrelated repositories.

A same-user shell can still access shared sessions, credentials and mounted
files, interfere with processes and make internet requests. A writable bind
mount changes host files directly. Worktrees prevent accidental editing clashes,
not unauthorized access. Keep untrusted code out of the signed-in environment;
use stronger isolation or decline execution. Restricted modes need enforceable
tool permissions and credential separation, not just instructions to agents.

Direct model traffic also bypasses the existing gateway. Enforce membership and
wall-clock limits, report observable usage, and reject unsupported hard inference
budgets. [The original probe](../../probes/copilot/README.md) saw a follow-up
inference attempt before ACP cancellation completed. Do not promise a zero-call
transition to wait without evidence. The [plan](plan.md) tests these limits
before changing defaults.
