# Implementation plan: one SMAT application container

**Status: [Stage 11.4 task environment trials complete](stage-11-4-trial-results.md#exit-decision).
[Stage 11.4.1 locked JavaScript trial](stage-11-4-1-javascript.md) complete; autonomous verification partial.
[Stage 11.4.2 native dependency management](stage-11-4-2-native-dependencies.md#exit-decision) complete.
Next: [Stage 11.5 autonomous working environment](stage-11-5-autonomous-working-environment.md).**
[Product and architecture](README.md) · [Stages 0–6](../isolated/README.md)

The primary target is one user on a Linux host running one application container
with a dedicated home and task mount. Bundle Copilot CLI and GitHub CLI inside
the image. Use a separate database service initially. The host needs a container
engine, not an installed agent harness. Test the signed-in subscription route
and alternative providers separately.

Start a single peer, let it recruit within operator limits, and return a useful
artifact or a clear account of unfinished work. Neither a benchmark, a Git
repository nor a user-specified team size should be a prerequisite.

## Design constraints

- **Keep SMAT a team harness.** Coordinate peers, enforce the task grants
  and resource limits SMAT owns, and keep simple layers such as disposable
  non-root containers. Use native package managers and operator-provided
  network controls. Don't build a sandbox platform, credential proxy or
  package resolver. Distinguish externally asserted policy from checks the
  harness actually performs.
- **Prefer existing tools.** Give peers an environment where they can use
  project, harness and OS tools before building SMAT equivalents. Add mediation
  for a demonstrated need, at the layer able to enforce it. Record the work it
  prevents and what the operator would need to maintain.
- **One controller, three deployment modes.** Build a process adapter for the
  application container first. Native host execution is a secondary option that
  can reuse that adapter without the host boundary. Keep the existing per-agent
  Docker adapter and its tests for evaluation and stronger isolation. Never
  silently switch from containerized execution to the host.
- **Separate deployment from recruitment.** The outer launcher owns container
  creation, resource limits and mounts. Only it needs access to Docker. The
  controller, supervisor and member tools run inside the image. The supervisor
  starts and reaps processes, never containers. Record deployment mode, image
  digest where applicable, harness version, provider profile, model, permissions
  and supported limits. Require compatible settings for recovery.
- **Peers decide how to work.** Keep [Appendix A](https://arxiv.org/html/2612.34628v1#A1)
  as the behavioral reference and preserve the [member operations](../isolated/platform-plan.md#member-api-v1).
  The skill submits a task; it does not assign roles. The controller checks
  leases, deadlines, concurrent and cumulative limits, not the merits of a plan.
- **Separate tasks from runs.** A task owns its objective, artifacts, approved
  repository context and current notes. A run owns membership, leases, inboxes,
  limits and execution records. Recovering a run restores existing peers;
  continuing a task creates a new run with fresh identities and permissions.
  Never carry forward active claims, private messages or an old approval by
  treating continuation as recovery.
- **State what can be enforced.** Preserve transaction guarantees. Keep
  hard model budgets on the isolated path. Reject unsupported hard-limit
  requests before direct CLI inference; unknown usage is not zero.
  Do not present worktree separation as host or credential isolation. A shared
  container is for trusted workloads. Do not promise protection from same-user
  shell access to the controller, persistent home, peers or mount contents.

## Provider choice applies to every harness

A **harness** runs a session and tools. A **provider** supplies model inference.
Select them independently wherever the harness permits. Start with one provider
profile and model per run, inherited by recruits. The adapter translates the
profile into the harness's supported configuration; it does not implement a
second agent loop. Different providers within one team are not required for the
first release.

- **Discover before launch.** List supported provider/model combinations and
  authentication methods for the installed harness version. Allow its configured
  default or an explicit profile. Include user sign-in, API-key providers and
  OpenAI-compatible endpoints (including local models) where supported. Do not
  imply that every harness supports every endpoint or subscription.
- **Keep credentials with their owner.** Use native sign-in or a named secret
  reference. Store only non-secret route metadata. Do not put credentials in
  task text, tool arguments, board notes or exports. Show the selected provider
  and model before live use. Reject an unsupported combination, missing access
  or unexpected route change on resume rather than silently changing providers.
- **Low-cost Copilot checks.** For explicitly authorized paid inference, use
  `gpt-6-luna` or `mai-code-2-flash`. Verify the exact model is offered to the
  signed-in account and verify token pricing before starting. Pin the
  selected model for the run. If unavailable, stop rather than using `auto`
  or silently switching. Do not select `gpt-4.1` for live checks.
- **Test each route.** Record observed token/cost data and enforceable limits
  separately for each harness/provider pair. Use a local fixture or an already
  available provider for routine checks. No new subscription should be required
  to run the adapter test suite. Live calls may still cost money; require opt-in.
  Test endpoint reachability from inside the container: `localhost` is not the
  host. Use an explicitly configured network route, not host networking.

## Stage 7 — Prove the single-container deployment

[Run the probe](../../probes/harness/README.md) · [Tested matrix and decision](stage-7-container-probe.md)

Build a disposable probe image containing the SMAT controller and supervisor,
Copilot CLI, GitHub CLI, Git, Python, Node.js, CA certificates, web utilities
and SMAT MCP tools. Record versions and the image digest. Run as a non-root user
with `HOME=/smat-home`, a dedicated home mount, a selected `/work` mount and
writable temporary storage. Start with disposable data. Never mount the host's
home, Docker socket or SSH agent. Use a separate MySQL fixture if the probe
needs the current controller; the PostgreSQL port is not a prerequisite.

Reuse the [original probe scenarios](../../probes/copilot/README.md) with
scripted inference first. The following checks are for a minimal probe, not a
second production supervisor. Record offline and **explicitly authorized live**
results separately; a mock login cannot prove subscription compatibility.

| Check | Required evidence |
| --- | --- |
| Image and host boundary | Start without privileged mode, host networking or published control ports. Check read-only application files, mount ownership, dropped capabilities, no privilege escalation, CPU/memory/PID limits and no Docker access. |
| Sign-in and replacement | Sign in to Copilot and `gh` separately inside the container. Replace it using the same mounts. Check access without printing secrets, including headless keyring behavior. Record a re-login requirement if persistence fails. |
| Provider routing | Confirm the intended subscription route without inherited offline or relay overrides. Exercise another supported profile and reject an invalid one. Never fall back to a different account or paid provider. |
| Concurrent sessions | Run two ACP processes against the same signed-in installation with distinct session IDs, worktrees and member tools. Verify no cross-delivery of messages or private markers in normal operation. |
| Internet and GitHub | Fetch an approved public document and read an authorized test issue with `gh`. Verify a missing grant or offline network gives a clear failure. No publication is needed. |
| Recruitment and exit | Start one member, add a peer on demand through a test recruitment request and stop it independently. Show that no new container was created and no child process was left behind. |
| Wait and cold recovery | Observe cancellation races and checkpoint durability. Replace the whole container and resume the original session IDs, worktrees and tool results, not fresh sessions. Report gaps in inference visibility. |
| Permissions and receipts | Check ACP permission callbacks, denied tools, subagent controls and evidence for visible messages, handoffs and delivery receipts without the gateway. Record where unrestricted shell access invalidates a restriction. |

**Exit:** publish the tested matrix, failure cases and a go/no-go decision.
Missing authentication persistence blocks unattended replacement, not explicit
re-login. A failed private reload or inability to stop a process blocks
wait/resume. Keep workloads requiring a verified pre-request inference fence on
the isolated path.

## Stage 8 — Supervise member processes inside the container

[Operating guide and fault-test results](stage-8-process-supervision.md) · [Run the scenario](../../probes/harness/process_test.py)

Separate process launch, prompt delivery, checkpoint, restore and teardown from
[per-agent Docker operations](../../smat/supervisor.py). Adapt the [ACP dispatcher](../../smat/dispatcher.mts)
to spawn `copilot --acp` over stdio in the assigned directory. Use one process
group per peer, reap descendants and verify ownership before stopping anything.
Bind the MCP channel to the member lease, not model-supplied identity fields.
Reject stale channels on pause, retirement or replacement. Keep control endpoints
private. Evaluate separate controller and worker identities before trusting
worker-supplied data or exposing database or publication credentials.

Handle container shutdown signals: stop admissions, checkpoint where possible,
then terminate and reap remaining processes. On abrupt loss, reconcile durable
leases, session IDs and receipts before dispatch. Never reuse a PID as proof of
ownership across container lifetimes. A waiting member must have a confirmed
checkpoint and no running process. Do not report an interrupted checkpoint as a
successful wait.

Replace gateway-dependent evidence deliberately. Build copied handoffs from
approved visible events only, never by cloning a CLI home. Reject an unsafe
copy before admitting a recruit. If urgent display cannot be confirmed, use
ordinary durable delivery rather than dropping a message. Retain completion
receipts and report uncertain replay after interruption.

**Exit:** demonstrate A recruiting B, B recruiting C and A retiring without
stopping either recruit. Race explicit wake with a timer, restart the supervisor
mid-delivery, then kill and replace the container with active and waiting peers.
Verify one restored identity per member, no orphaned children and no duplicate
committed mutations. Re-run the isolated regression suite.

## Stage 9 — Workspaces, artifacts and task continuation

[Operating guide and exit checks](stage-9-task-workspaces.md) · [Task probe](../../probes/harness/task_scenario.py)

Support `/work` as an ordinary directory, a mounted repository or the output
location for a remote task. Validate the mount and record its identity before
launch. On resume reject a different workspace. Prefer a read-only source
mount for reviews. Keep state and a task-owned clone with one worktree and
branch per member under `/smat-home/tasks/`. Preserve relative paths across
replacements. Do not rely on a host worktree's external `.git` metadata being
mounted. Preserve the user's checkout and uncommitted changes.

Let peers explicitly publish artifacts or integrate commits;
report conflicts rather than overwriting another peer's work. Preserve artifacts
and outstanding changes after retirement. Keep current board state distinct from
revision history. Trial notifications to readers of edited or deleted notes.

**Exit:** continue a report-writing task without Git, retaining cited sources
and current notes but no stale claims. In a repository task, integrate two
independent changes, surface a conflicting change and recover after a restart
without modifying the original checkout.

## Stage 10 — Internet and GitHub workflows

[Operating guide and limits](stage-10-github-workflows.md) · [Offline GitHub scenario](../../probes/harness/github_scenario.py)

Treat external content as untrusted input. Define the available tools for each
permission profile before starting a run. Enforce permissions at execution, not
only in the cooperation prompt. If a tool grants unrestricted shell access, it
cannot be offered as read-only. Keep untrusted code in a suitable sandbox or
decline execution. Authentication does not grant task-specific consent.

| Action | Proposed default |
| --- | --- |
| Read or edit task-owned files | Allow within the assigned workspace. |
| Fetch web sources; inspect GitHub issues, PRs and repository metadata | Allow approved read tools and destinations; avoid sending private task data in queries. |
| Execute repository scripts, tests or dependency installs | Require an appropriate trust decision or isolated execution. |
| Push a branch, comment, open a PR or update an issue | Require explicit authorization for the target and action. |
| Merge, force-push or delete remote resources | Deny by default; never infer permission from authorization to open a PR. |

Use the image's Git and `gh` first; consider GitHub MCP where useful.
The container is not an authorization boundary between its processes. Do not
expose write-capable credentials to an unrestricted shell in a restricted run.
Use a separately protected publication tool or return a local patch for the
operator. Test permission denials at the actual execution boundary.
Check remote identity, repository access and permissions separately from model
access. Record the issue snapshot and base SHA. Present the integrated diff,
checks and proposed publication. Bind approval to the intended repository,
revision and action. Reconcile interrupted writes against GitHub before retrying.

**Exit:** use fixtures or a test repository to turn an issue into a reviewed
branch and proposed PR. Prove read-only review creates no public side effects,
denied publication preserves a local result, and a lost response does not cause
a duplicate PR. Test an issue comment that attempts to grant itself permissions.

## Stage 11 — CLI and `/smat` skill

[Implemented: host launcher, detached supervision, decision workflow and offline two-chat check](stage-11-launcher-skill.md).

Build a thin host `smat` launcher to select the application image and mounts,
initialize the dedicated home, attach a terminal for login or `smat shell`, and
forward commands to the running application. Have `smat login copilot` and
`smat login github` invoke the installed tools inside the container, not host
credentials. Keep the application alive independently of an attached terminal.

Provide an in-container CLI for starting, following, steering, pausing, resuming,
stopping and continuing work. Install the `/smat` skill inside the environment.
The skill passes a single task description to the CLI. The operator sets
permissions and limits with dedicated-home defaults or explicit launch flags.
Do not forward the launcher's entire conversation. Keep the supervisor
independent of that chat. Report artifacts, verification, unresolved questions
and any published URLs.

**Exit:** launch from the skill, disconnect the initiating chat, inspect the same
task from the CLI and continue from a new chat. A blocked task requests a user
decision rather than reporting success or silently escalating permissions.

## Stage 11.1 — Autonomous workspace tools

**Before packaging:** [implemented mechanics and limitations](stage-11-1-autonomous-workspaces.md). Shared drafts are versioned trees with disposable job copies, not a live shared process filesystem. The following describes the design target.

Give the team an outcome and the authority to
work towards it. Peers choose the tools, division of work, order of integration
and evidence needed to call the task complete. The controller enforces grants
and resource limits, not a plan, a fixed team structure or a sequence of steps.

### What the paper establishes

[Appendix A.1–A.2](https://arxiv.org/html/2612.34628v1#A1.SS1) describes a shared
board and direct messages, equal recruitment authority, and disabled native
Copilot subagents. ProgramBench used an isolated **workspace per member**;
SWE-sweep and Terminal-Bench 4.1 used **one shared workspace per team**.
Terminal-Bench started with one member, not a permanently solo worker. Starting
sizes and cumulative caps varied by benchmark.

The [paper](https://arxiv.org/abs/2612.34628v1) explicitly describes disabling
internet access on ProgramBench. Preventing answer lookup is a plausible
reason, not an established general requirement. Neither a workspace layout nor
hardware specifications tell us which commands, credentials, network routes or
OS permissions were available. Treat those details as unknown, not evidence of
unrestricted access or a particular sandbox. Revisit these assumptions if the
authors release their implementation. The following are **our design choices**.

### Give peers a shared place to work

- For everyday collaborative tasks, target one task-owned working directory
  where peers can see and test each other's **uncommitted** changes. Sharing the
  board or an integration branch alone is not equivalent. Keep the operator's
  checkout, index and unrelated files untouched. Keep sessions and inboxes private.
- Let peers use the board and messages to coordinate edits. Detect conflicting
  writes, preserve drafts and surface diffs rather than silently overwriting work.
  Claims signal intent, not exclusive ownership. A peer leaving must not discard
  another peer's changes or terminate a shared build it no longer owns.
- Keep [per-peer worktrees](stage-9-task-workspaces.md#git-workflow) available
  when parallel changes, dependencies or independent checks benefit from them.
  Peers choose the task base, integration tip or a teammate's commit, exchange
  changes, and resolve conflicts. Do not prescribe a branch per role or always
  start from `main`. Record workspace locations, revisions and outstanding edits
  so recovery never resets a dirty tree to the last recorded commit.

### Let peers choose how to solve the task

At Stage 11 peers could inspect committed files, stack changes and resolve some local
conflicts, but could not run repository tests. **Provide general-purpose tools,
not one controller operation per development workflow.** Within a run's grants,
all peers should be able to:

- Explore the tree, search across files, inspect diffs, patch ranges, create,
  rename and remove task files. Support non-Git tasks and generated artifacts.
- Run ordinary commands, scripts, compilers, linters and test runners with a
  selectable working directory, bounded output, exit status and cancellation.
  Support task-local dependencies and background jobs where authorized. Let a
  peer reproduce a failure, change its approach and rerun checks without asking
  the operator to approve each command.
- Use Git to inspect history, compare revisions, branch, merge and resolve
  conflicts. Reconcile native changes with the controller's durable Git state
  before integration or recovery. Allow fetching an updated authorized base
  without implicitly changing a pinned review target or reusing an old approval.
- Consult documentation, issues, PRs and CI through permitted network routes.
  Return a local patch, report or proposed PR with actual verification evidence.
  Distinguish a test run from a proposed test; invalidate earlier results when
  the tested tree changes. Keep recruitment through `recruit`, not native
  subagents or a hidden hierarchy of harnesses.

### Authorize capabilities once, enforce them at execution

1. Extend [launcher defaults](stage-11-launcher-skill.md#configure-launcher-defaults)
   with independently selectable workspace, execution and network permissions.
   Show the effective grants and limits before launch. An explicit `--access
   review` must prevent edits to the reviewed tree even through a shell. Testing
   a disposable copy requires execution permission; `edit` alone does not grant
   execution, network access or publication. Keep offline evaluation with fixed
   inputs and no external lookup separately reproducible, not mandatory for
   ordinary work.
2. **Prove the execution boundary before enabling commands.** A shell in the
   current signed-in, same-UID application can bypass tool restrictions. Test
   a task-scoped execution environment with only granted files, disposable
   scratch space and tools. Keep controller state, sessions, database and login
   credentials, host mounts and Docker control outside it. Check subprocesses,
   build hooks and dependency installers against the same rules. If the single
   container cannot enforce a requested profile, use an explicitly selected
   isolated runner or refuse execution. Never fall back to the operator shell.
3. Track job ownership, resource use, timeouts and cleanup across pause, stop,
   retirement and restart. Reconcile interrupted commands before retrying. Test
   whether the current 120-second default and 300-second ceiling allow a real
   build and repair cycle; support configurable longer runs before claiming
   unattended completion. Keep [Stage 10](stage-10-github-workflows.md) approval
   checks outside the execution environment. Ask only for missing authority or
   a genuinely blocking decision, not for routine planning or role assignments.

### Exit criterion

**Met.** See the [one-peer start and separate follow-ups](stage-11-1-autonomous-workspaces.md#live-exit-trial)
and [deterministic checks](stage-11-1-autonomous-workspaces.md#deterministic-verification).

Give one starting peer a repository, an authorized issue and this instruction:

> Implement issue #123, verify the changes and prepare a pull request.

Use a realistic fixture with a reproducible failing test and overlapping work.
Do **not** supply a plan, preassign a tester, script the agents' decisions or
require a particular team size. Demonstrate that the team organizes the work,
implements the fix, runs and interprets real tests, resolves integration problems
and verifies the final tree without operator direction. Return a reviewable diff,
proposed PR title and body, tested revision, commands, results and any remaining
limitations. Preparing the PR must not publish it.

Test the mechanics separately with deterministic fixtures: a peer tests another's
uncommitted edit, peers integrate dependent branches and resolve a conflict,
a restart preserves work, and denied commands or network access cannot expand
grants. Confirm offline evaluation stays offline and the operator checkout is
unchanged. A scripted tool demonstration alone does not establish self-management;
record a model-driven run and its interventions separately, with explicit opt-in
for any paid inference.

## Stage 11.2 — Autonomous software investigation, design and implementation handoff

**Complete:** [offline preflight](stage-11-2-preflight.md) and
[five live experiments](stage-11-2-software-investigation.md#five-experiments).
A fresh team [implemented and verified the accepted links baseline](software-investigation-trial-results.md#5-implementation-handoff).
The original MkDocs comparison was blocked by tooling; a [scripted render](stage-11-4-preflight.md#buffered-or-streaming)
and the [full autonomous replay](stage-11-4-trial-results.md) both worked.
The pilot did not establish an advantage over approved links.
Tested trial limits: one starter, six concurrent, twelve cumulative and
1,800 seconds. Preserve defaults and peer-led recruitment; never fill spare slots
automatically or treat team size as a success criterion.

Start with a problem, not an implementation ticket. Investigate documentation
for people and agents across independently owned projects. Compare approaches,
design a pilot, obtain independent review, revise for a changed requirement and
put the package to the user. Only after acceptance, give a fresh task one small
slice to implement from the approved deliverables, without prior team context.

**Exit:** report each experiment and a separate offline Go availability check.
Distinguish a reviewable design from a demonstrated handoff: the latter needs
an independently verified implementation without unplanned direction.

## Stage 11.3 — General-purpose autonomous tasks

**Complete:** [Live results](general-task-trial-results.md) · [Fixtures and offline checks](stage-11-3-preflight.md).
Three trials met their briefs. One missed commercial restrictions and two
left correct files unpublished. See [trial briefs, shared conditions and scoring](stage-11-3-general-purpose-tasks.md).
Evaluate non-software work without a repository: evidence review, data analysis,
public research, a multidisciplinary decision, delivery in multiple formats and
revision after new evidence. Peers may use code and choose whether to recruit.

**Exit:** report five fresh tasks and one continuation. Verify the actual files,
claims and calculations independently. Record limitations and assistance rather
than adding tools until the team passes.

## Priorities after Stage 11.3

The first operational target is a developer using the CLI or `/smat` to turn
an issue into a tested change and a reviewable draft PR. GitHub already gives
that work a versioned home once publication is approved. It does not preserve
unpublished drafts, private reports, sessions or controller state.

Build on the native tooling trials. First evaluate a connected workspace where
peers can choose tools and manage their own repositories. Reuse it for public
research before deciding whether to extend SMAT retrieval. Keep file exchange
small. Then package the Docker workflow (Stage 12) and test harness and provider
choices (Stage 13).
[Broader interfaces and deployment alternatives](#after-stage-13) come later.
These are planned evaluations, not new permissions or claims of support.

## Stage 11.4 — Autonomous task environments

[Proposal and trials](stage-11-4-autonomous-task-environments.md) · [Scripted controls](stage-11-4-preflight.md) · [Shared acquisition contract](stage-11-4-autonomous-task-environments.md#shared-acquisition-contract)

Let peers choose a toolchain under a standing operator policy without installing
it on the host or in the signed-in application. Separate acquisition, installation,
execution and reuse. Keep the offline profile. Bound task storage and lifetime;
record source, version, integrity checks and any intervention. A public document
lookup grant is not permission to install or run code. Use [operator destination
filters](stage-11-launcher-skill.md#limit-peer-destinations), not connected shells.
Test whether native resolvers can obtain non-core libraries without maintaining
one resolver per ecosystem. Record root-only OS dependencies separately.

**Evaluation complete.** [Four unassisted product outcomes](stage-11-4-trial-results.md#exit-decision):

- Harbor rendered with MkDocs and shared an installation between peers.
  Completion batching and confirmed reads now avoid redundant turns.
- An unfamiliar Go project went from a reproduced failure to a verified fix.
  The peer used a third-party wheel, not the upstream SDK archive. Destination
  controls do not establish publisher identity.
- The language-neutral CLI passed using the runner’s Python and Make. No
  acquisition needed. Offline continuation is scripted evidence only.
- The [web tracker](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application)
  ran without dependencies beyond the runner. The team acquired verification
  tools. Independent UI tests passed, but one embedded-browser probe failed
  on replay. The separate locked-project trial follows below.

[Technology selection findings](stage-11-4-technology-selection.md) distinguish
application language, distribution channel and verification tools. The [Sitekeep follow-ups](stage-11-4-selection-results.md)
cover npm integrity, neutral descriptions and runtime availability. Browser
prerequisites remain separate from package management. Defer model and
harness comparisons to Stage 13.

## Stage 11.4.1 — Locked JavaScript project

[Scripted controls and autonomous results](stage-11-4-1-javascript.md).
The team fixed the React project, but reached 128 jobs with 89/95 locked
archives. The six missing packages totalled 41,373 bytes. Independent native
checks and Chromium passed; the team verified only with a substitute.
Even a complete [tarball-only cache](stage-11-4-1-javascript.md#development-without-a-complete-lock)
could not generate a lock or resolve a requested version change. Defer the
pinned acquisition manifest; batching known URLs doesn't resolve dependencies.

## Stage 11.4.2 — Native dependency management and controlled egress

**Complete.** [Exit decision](stage-11-4-2-native-dependencies.md#exit-decision) · [Trial matrix](stage-11-4-2-native-dependencies.md#trials-and-scoring) · [External controls](usage-and-egress-references.md#comparing-egress-boundaries)

The [approved experimental baseline](stage-11-4-2-native-dependencies.md#approved-baseline-external-docker-bridge)
uses disposable non-root jobs on an outbound Docker bridge with the operator's
network DNS filtering and SMAT acquisition **off**. No proxy prerequisite.
[Scripted controls](stage-11-4-2-preflight.md) passed locked installation, new
lock creation and a paired dependency update with clean offline replay. The
ordinary scratch budget filled. The [experimental broker](stage-11-4-2-preflight.md#broker-preflight)
passed two cold builds with larger environment budgets and passed cleanup
after a recovery fix. In the [autonomous comparison](stage-11-4-2-dispatch-results.md),
one peer ran the project tests, build and Chromium checks in six jobs versus
128 jobs without a complete install in Stage 11.4.1. Network traffic and model
costs were not measured. The [CSV feature trial](stage-11-4-2-feature-results.md)
added a new dependency without changing existing versions. A clean offline
install reproduced the build and 20 browser downloads passed. In the
[greenfield trial](stage-11-4-2-greenfield-results.md), one peer built and
verified a React app from an empty repository. Two offline replays matched
the build. Six Node downloads illustrate the cost of disposable jobs. The
[Go maintenance trial](stage-11-4-2-go-results.md) updated two modules,
verified their checksums and reproduced the library build offline without
changes to SMAT. Keep offline defaults and optional mediated retrieval.
The experimental bridge requires explicit grants on both broker and run.
Defer the Node 26 migration and restricted installer comparison.

## Stage 11.5 — Autonomous working environment

[Environment and tool choices](stage-11-5-autonomous-working-environment.md) · [Repository trials and scoring](stage-11-5-repository-trials.md)

Start with public network access, non-root commands and persistent task
storage. Launch one peer from a brief, optionally with mounted inputs. Record
which tools the harness exposes, which the runner provides and what the team
installs or cannot use. Compare OS installation options only if justified.

Use multi-issue GitHub work as the first live test, not a requirement for every task.
Observe how peers discover `AGENTS.md`, choose repositories and refs, divide
changes across projects, handle upstream movement and recover work. Default
owners resolve names; the forge determines access. Start with public reads
and local handoff. Test publication separately on disposable fixtures.

**Exit:** independently verify workspace persistence and cleanup, tool and
instruction handling, issue decisions, changes, replies and actual external
effects. Identify a reusable profile and unresolved gaps for research and
packaging. Retain the pinned issue path.

## Stage 11.6 — Public resources and research

[Native-first proposal and trials](stage-11-6-public-resources-and-research.md) · [Conditional mediated alternative](stage-11-6-public-resources-and-research.md#public-transport-and-limits)

Use the verified Stage 11.5 environment first. Can the team modernize GitHub
Actions and reusable workflows, retain the exact schema used for validation,
and improve the [fleet decision](general-task-trial-results.md#3-public-research)?
Compare evidence with the existing small lookup path. Separate source
discovery, download, interpretation and reproducibility.

**Exit:** independently check exact bytes, offline validation, migration
compatibility, citations and commercial eligibility. Only propose additional
SMAT retrieval or evidence features for observed gaps. No change to the
default offline command profile.

## Stage 11.7 — Minimal filesystem exchange

Keep the host workflow usable from the CLI or launcher skill. A mounted input
folder and a separate operator-selected output directory are enough. The
[shared draft](stage-11-1-autonomous-workspaces.md#boundaries-and-recovery)
is a versioned tree, not a live directory. Existing `--allow-output` writes
explicit publications only; a writable mount would not have delivered either
venue draft.

**Exit:** without Docker internals, list and retrieve selected published files
or draft paths at a specified run and revision. Replay the [venue continuation](general-task-trial-results.md#6-changed-evidence):
recover both generations without overwriting inputs or older files, verify
hashes and links, and export only the two public files without the briefing.
Keep draft and publication labels distinct. No general document store, live
bidirectional synchronization or web UI is required.

## Stage 12 — Package, install and operate the application

Package the verified execution profiles and document prerequisites and gaps
from Stages 11.1–11.7. Keep CLI and agent operation sufficient. Exercise the
[GitHub issue workflow](stage-10-github-workflows.md) on a controlled repository:
inspect the issue, implement the change, run the project's tests against the
proposed tree and show the operator the results and any unverified work before
publication. Preserve separate approval for pushing the branch and opening a
draft PR. Verify that the reviewed revision is the one published. Never infer
permission to merge. Use a scripted remote unless live writes are authorized.

Ship a versioned application image, a user-local launcher and a Compose example.
Keep the database in a separate service on a private network with a persistent
volume, or connect to an existing server. Never install a database daemon inside
the application image. Document mount permissions for the host UID/GID, sensitive
home storage, tool update policy, backup and restore of both volumes and database,
and rollback to a compatible image. Preserve task data on uninstall by default.

Provide diagnostics and uninstall instructions. Check CLI
compatibility, tool availability, storage, authentication and enabled capabilities
without printing secrets. Preserve existing skills and user configuration. Show
active peers, claims, waits, deadlines, outstanding approvals, usage coverage
and artifact locations. Provide explicit retention and cleanup controls.
[Probe cumulative Copilot usage](usage-and-egress-references.md#measuring-direct-cli-usage)
separately from hard budget enforcement.

### Operator-provided images, skills and MCP servers

Decide **whether and how** to support each extension; none is required for the
stock installation. Use the [Stage 11.5 inventory](stage-11-5-autonomous-working-environment.md#which-tools-can-a-peer-use)
to identify recurring operator work. Compare a stock install with one change
at a time:

- **Images:** distinguish a custom command runner with project libraries from
  a replacement application image containing the harness and controller.
  Identify the trust and maintenance owner, pinned image, compatible entry
  points, UID, mounts, tool versions and update/rollback requirements. Verify
  the launcher reports incompatible profiles before starting a task.
- **Skills and MCP servers:** decide which operator-selected extensions, if
  any, the harness may load. Check scope, source, version, credentials, process
  and network access, tool conflicts, startup failure and removal. Distinguish
  user-installed extensions from repository guidance and the built-in SMAT
  server. Reading `AGENTS.md` must not silently install or enable a server.
- **Lifecycle:** show the effective profile for starter and recruits, test
  recovery, continuation and image replacement, then restore the stock setup.
  Record unsupported combinations rather than promising arbitrary plugins.

### PostgreSQL as a replacement for MySQL

**Recommended server database to evaluate: PostgreSQL.** It supports the
transactions, row locks and session-level advisory locks SMAT needs. This is a
port, not a connection-string change. The [isolated setup](../isolated/stage-1-single-worker.md)
still requires MySQL. Keep it as the reference for the first process probes;
the storage port can proceed independently of Copilot authentication.

1. Replace the PyMySQL connection layer in [db.py](../../smat/db.py) with a
   Psycopg implementation using mapping rows. Keep transactions short and
   preserve the controller's run-first `SELECT … FOR UPDATE` lock order. Test
   isolation levels and affected-row semantics rather than assuming identical
   behavior between engines.
2. Create PostgreSQL migrations alongside the immutable MySQL history. Replace
   InnoDB-specific DDL, binary fields, JSON conversion and auto-increment IDs
   with PostgreSQL equivalents. Use `INSERT … RETURNING` for inbox and wake
   sequence IDs. Preserve checksums and test upgrade, rollback and restart.
3. Replace MySQL `GET_LOCK` with advisory locks for migrations and supervisor
   ownership. Use a dedicated session for the run lock, not a transaction held
   open during model calls. Stop dispatch on loss of ownership. Test competing
   supervisors and takeover after disconnection.
4. Verify [board search](../../smat/board_query.py) case handling, Unicode,
   wildcard escaping, revision visibility and pagination. Run the same capacity,
   stale-lease, conflicting-edit, delivery, wake, spend and crash tests against
   both databases. Rehearse backup, restore and import of stopped runs, checking
   event order, receipts, sequence counters and retained notes.

Adopt PostgreSQL in place of MySQL only after parity and migration checks pass.
This does not commit the project to maintaining two server backends indefinitely.
SQLite with WAL remains a separate optional investigation for a serverless
single-user install, not a third required backend.

**Exit:** on a clean Linux host with Docker but no installed harness, initialize,
sign in, run a task, replace the application container, restore and continue the
task, then uninstall without losing data. Verify the launcher reports missing
mounts and incompatible images rather than creating an empty replacement home.
Only make the shared container the default once stages 7–12 meet their exit
criteria. Report the limits of each evaluated profile rather than requiring
every toolchain or source to work. Test native host execution separately if
offered; it is not the fallback for container errors.

## Stage 13 — OpenCode first, then other harness candidates

Package supported harnesses in the image, not on the host. Verify provider
login, tool permissions and persistence through image replacement for each.

**First additional adapter: [OpenCode](https://opencode.ai/docs/acp/).**
Launch `opencode acp` over stdio and reuse the ACP transport, not Copilot CLI
flags or session assumptions. Start with one process and working directory per
member: OpenCode can share MCP servers among sessions in a directory. Verify
permission callbacks, subagent restrictions, tool registration, cancellation
and cold session reload in the correct project. Exercise two [provider profiles](https://opencode.ai/docs/providers/)
with the same task, including a local or fixture-backed route where possible.
Verify that changing a directory's default model cannot silently redirect a run.

### Coding profiles to compare

Keep the [harness and inference route](#provider-choice-applies-to-every-harness)
separate. Repeat the same issue-to-tested-change exercise against a pinned
fixture. Compare test results, operator setup, authentication, usage visibility
and cost where measurable. Do not assume subscription pricing or model access
transfers between harnesses. Repeat the [tool and instruction checks](stage-11-5-repository-trials.md#repository-instructions)
for each adapter: compare actual tool exposure and project guidance handling,
not just model names or advertised features.

1. **Subscription:** retain Copilot CLI with its supported sign-in as the
   reference for individual operators.
2. **Required gateway:** test a compatible harness with a named self-hosted
   gateway profile, using [TrueFoundry](https://www.truefoundry.com/emea) as
   a target, not a claim of compatibility. Verify the actual endpoint, trust
   configuration, authentication, model aliases, streaming and tool calls.
   Start with a local fixture, including denial and outage tests. Use a real
   gateway only with separate authorization. The configured route must hold
   for recruits, recovery and continuation under that policy. If unavailable,
   stop visibly; never fall back to direct inference or a personal login.

Gateway policy applies to model traffic. It does not grant GitHub publication,
public document lookup or package downloads. Record those separately.

### Gateway and local server test matrix

Test OpenCode first. Repeat the relevant cases for Freehand or another harness
when evaluating its adapter. These are **candidate routes, not verified
integrations**. Choose available examples rather than requiring every service,
subscription or local model to run the suite.

| Route | Candidates | What to check |
| --- | --- | --- |
| Hosted gateway | [Vercel AI Gateway](https://vercel.com/ai-gateway), [OpenRouter](https://openrouter.ai/) | Provider configuration, model identifiers, routing restrictions and reported usage. |
| Local inference server | [Lemonade](https://lemonade-server.ai/), [LM Studio](https://lmstudio.ai/), [Ollama](https://ollama.com/) | Reachability from the application container, loaded model, tool support and behavior under concurrent requests. |
| Required organizational gateway | Self-hosted TrueFoundry | Enforce the approved route even when another profile is available. Hosted or local trials do not establish enterprise compatibility. |

Treat Chat Completions (`POST /v1/chat/completions`) and Responses
(`POST /v1/responses`) as separate OpenAI-compatible interfaces. Record which
interface the installed harness actually uses, including any native provider
integration. Verify the configured base URL and path rather than assuming a
common prefix. A passing call to one endpoint does not establish support for
the other, or for another harness using the same model.

Record one result per **harness version, provider or server version where known,
model and API**. Start with a fixture. On authorized routes, exercise streaming,
a SMAT tool call and its result, cancellation and resume through the harness,
then run the coding comparison above. Distinguish unsupported combinations,
untested routes and observed failures. A direct HTTP probe alone does not count
as a working harness profile.

### Other harness candidates

Prioritize harnesses testable without
buying another subscription. Check the following before choosing the next one:

| Candidate | Integration question |
| --- | --- |
| [Freehand](https://github.com/microsoft/freehand) · [paper, v2](https://arxiv.org/html/2612.02442v2) | Its model manages context and acts through Bash. Can a headless session expose member-bound tools, safe handoffs, cancellation and durable resume? Start in containment: it does not sandbox shell commands. Probe its [OpenAI-compatible provider](https://github.com/microsoft/freehand#models-and-providers). |
| [Pi](https://pi.dev/) | Use [RPC mode](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/rpc.md) over stdio, not ACP. Test tool extensions, event receipts and persistent sessions with explicit provider and model selections. |
| Claude Code and Codex | Later options if there is demand and suitable test access. Apply the same provider and lifecycle requirements. |

### Adapter acceptance

**Exit for each adapter:** demonstrate two peers, handoff privacy, workspace
separation, wait/wake and crash recovery. Publish tested harness versions,
provider profiles, authentication requirements and unsupported features.
Verify an explicit provider choice survives recruitment and resume, and an
invalid choice fails before work starts. Do not call a headless prompt or a
successful login a complete adapter. Revisit the [Copilot SDK option](../isolated/copilot-sdk-adapter-proposal.md)
only if the native CLI cannot satisfy a concrete requirement.

### Freehand investigation

Freehand's [experimental Copilot adapter](https://github.com/microsoft/FreeHand/blob/main/docs/copilot.md)
uses the official Copilot SDK's single-turn and history-import APIs. It is a
reference for separating the model provider from the agent loop, not evidence
that SMAT can already run Freehand workers. OpenCode remains the first additional
adapter. Track these upstream discussions before designing a Freehand adapter:

| Discussion | What to investigate |
| --- | --- |
| [Gateway OAuth #734](https://github.com/microsoft/FreeHand/issues/734) | Device sign-in and short-lived bearer tokens for gateways without API keys. Check refresh and failure behavior during a long task or a resumed session. |
| [Claude Agent SDK #349](https://github.com/microsoft/FreeHand/issues/349) · [proposed implementation #935](https://github.com/microsoft/FreeHand/pull/935) | Can the installed Claude Code client handle authorized sign-in while Freehand retains control of tools and history? Check subscription eligibility, cancellation and replay before offering the route. |
| [TypeScript discussion #68](https://github.com/microsoft/FreeHand/issues/68) · [unofficial port](https://github.com/dancvv/freehand-ts) | Evaluate the port's reported ACP support against the same lifecycle tests as OpenCode. The port is independent, not an announced upstream migration. |

The [Freehand paper, §5.2 and Appendix G.4](https://arxiv.org/abs/2612.02442v2)
describes a “crutch-to-cage” effect: structure that helps less capable models can
constrain stronger ones. [Adaptive-FREEHAND](https://github.com/Varun-Esarapu/harness)
is an independent experiment with capability-based guidance, cache-aware context
editing, validated transcript changes and recovery from provider errors. These
are proposals to test, not verified improvements in SMAT.

Compare minimal and adaptive settings on the same tasks with both a smaller and
a frontier model. Record task success, retries, cache usage where available and
whether private context survives a wait. Keep peer creation under SMAT control:
disable independent child-agent spawning or route it through `recruit` so that
membership limits and handoff rules still apply.

## After Stage 13

These are independent investigations, not prerequisites or commitments to
replace the CLI, Docker or the single-application design.

### Operator interfaces and integrations

Use actual operator friction to decide whether to add a controller web UI,
MCP integration, external durable storage or native document creation. Compare
against the CLI, filesystem exchange and GitHub workflow. Reuse the same task,
revision, audience and approval rules. Decide which system owns a revision,
how identities and permissions map, and how retries avoid duplicate writes.
A new interface should not require a new deployment platform.

### Deployment and isolation

Evaluate SMAT as a client or workload of an existing managed runtime such as
[OpenShell](usage-and-egress-references.md#comparing-egress-boundaries), not
as a replacement for its sandbox, credential or network policy features.

Compare the packaged Docker baseline with a local Kubernetes distribution
such as K3s and, if justified, a managed cluster. Evaluate Podman or Apple's
`container` separately as local container tooling, not Kubernetes distributions.
Distinguish changing the runtime from splitting the control plane and workers.

- Compare one application pod with separate workers or jobs. Identify where
  provider credentials, task state and command execution live, and what each
  boundary isolates. Test worker loss, rescheduling and controller recovery.
- Compare network policy and workload identity with and without a service
  mesh. Measure inter-pod authentication, traffic controls, latency and
  operational effort. A mesh is optional, not a reason by itself to migrate.
- Replace host-path assumptions explicitly: test input transfer, retrieval
  across nodes, persistent storage, concurrent access and coordinated restore
  of database and task objects. Verify a continuation after rescheduling.

Recommend a change only for a demonstrated benefit in isolation, portability,
recovery or capacity that justifies the added operator and storage burden.
