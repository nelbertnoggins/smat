# Stage 11.5 — Autonomous working environment

**Investigation proposed, not a launcher feature.** [Roadmap](plan.md#stage-115--autonomous-working-environment) · [Fixture, trials and scoring](stage-11-5-repository-trials.md) · [Current issue workflow](stage-10-github-workflows.md)

What can a team achieve with an objective, a connected container sandbox and
persistent task storage? Start with tools already available to the harness
and its commands. Observe what peers choose, install, share or cannot do
before deciding what else SMAT should provide. A repository is optional.

First test whether a second command and another peer can use the first peer's
files and task-local tools, including after recovery. Then test the environment
on repository work. [Stage 11.6](stage-11-6-public-resources-and-research.md)
will reuse it for research, not assume it needs Git or a new retrieval API.

## First application: repository work

> Assess the open issues in the project. Fix bugs and implement features where
> the requirements are clear. Prepare appropriate replies for the others.
> Leave the changes ready for review and explain what you verified.

A **change** is the unit of review. One peer may deliver several changes;
several peers may work on one change. Some issues need no code. The team
might discover that an open PR already solves a problem, or that the right
fix belongs in a shared library rather than the application in the brief.
Neither branch count nor team size is a success criterion.

## What the existing workflow decides

[Stage 10](stage-10-github-workflows.md#configure-a-run) deliberately supports
a narrower job. The operator selects one issue or PR. The controller
[selects a revision](../../smat/github.py#L173) before inference: default
branch tip for an issue, head for a review-only PR. A local Git input selects
committed `HEAD`. SMAT [imports one shallow revision](../../smat/workspaces.py#L196)
and [creates a branch per peer](../../smat/workspaces.py#L337). Remote code
is not the harness working directory.

Peers can already choose shared or private drafts, recruit, build on a peer's
commit and resolve conflicts. But [command jobs](stage-11-1-autonomous-workspaces.md#what-peers-can-do)
return selected files, not native refs or worktrees. Publication uses one
integrated tree, one new branch and one draft PR, with separate approvals.
There is no repository-wide issue queue or comment action. Keep this path for
a pinned task; don't use its topology as the expected answer to a broader one.

[Stage 11.4.2](stage-11-4-2-native-dependencies.md#exit-decision) showed that
native package managers could finish work that mediated acquisition impeded.
That motivates testing native Git and forge tools. It does **not** establish
that persistent shared state, broader access or autonomous publication works.

## First experiment: connected sandbox

Start with the simplest operator experience: launch the first peer from the
CLI or skill with an objective. Keep the board, messaging, supervisor and
harness processes in the application container, not on the operator's host.
Keep the database on the service network. The team needs a writable task
area, normal command execution and public outbound access. For repository
work it can use Git, a forge CLI, an HTTPS API or other available tools.

- **Brief only:** start empty. For Git work supply a locator, not a checkout,
  issue list, depth, target ref, branch plan or preassigned roles. Peers can
  read issues before cloning, inspect history, fetch other refs, use multiple
  clones or worktrees, or answer without a checkout.
- **Optional inputs:** the operator can instead share selected source or
  document directories. Record which inputs were provided, their revisions
  where applicable and whether edits can reach the host. Start with a
  read-only input and writable task storage, not an implicit home mount or
  write-through to the user's checkout. Compare this separately from discovery.
- **Team decisions:** peers coordinate via the board and messages. They
  decide when to recruit, how to divide work, whether to share a working tree,
  which changes depend on others, and how to test and present them. The
  launcher supplies access facts and limits, not a development procedure.

### What needs a prototype

The [existing connected broker](stage-11-4-2-native-dependencies.md#launching-the-experimental-profile)
can run a public Git and issue-read smoke test in a disposable job. Its
`--execution isolated` describes the container boundary, **not** an offline
network. `--network public` alone enables mediated lookup, not shell egress.
The bridge excludes `--github`, manual publication and mediated acquisition.
It cannot preserve an agent's clone between jobs. Do not bypass those checks
or describe a one-command clone as a durable workflow.

For the first team trial, evaluate a **task-owned Docker volume** available
at a stable path to connected non-root commands for that task. Let peers keep
files, downloaded tools, environments and evidence there. A new command still
has a fresh process environment, `/tmp` and container filesystem outside the
volume. Check actual reuse, not just file presence. Preserve native Git
metadata and worktrees across commands without projecting them
onto `peer/…` and `integration`. Start with one task area; peers choose its
layout. Test simultaneous use, cancellation, recovery and removal before
inference. Keep this writable state separate from the signed-in application
home, database and other tasks. Peers sharing it can overwrite each other's
work; Git locks and board claims are not isolation. Treat persisted project
configuration, hooks and executables as untrusted on reuse.

This is an experiment, not a requirement to implement a Git service or a
second workspace API. If persistence or authentication is unavailable, report
what the connected probe established and where it stopped. Don't quietly
substitute a controller checkout, a host shell or an offline run.

## Which tools can a peer use?

Inventory **the running profile**, not a product's feature list. Capture both
the configured tools and what is actually visible to a peer. A tool might be
built in, supplied by an MCP server, available only inside a command job or
added by the team. These routes need not share network access, credentials,
working directories or output limits.

| Layer | Starting evidence | What to check |
| --- | --- | --- |
| Harness | Copilot CLI, Claude Code, OpenCode and Codex may offer a web fetch or search tool. Minimal configurations such as Freehand, mini-SWE-agent or Pi may depend on shell commands instead. | Identify version, adapter settings, actual tool list and execution location. Check whether a fetch returns a summary, text or a reusable file. Treat these as hypotheses, not a product ranking. |
| SMAT adapter | The [Copilot process adapter](../../smat/process_runtime.py#L51) selects `smat-*` tools, disables built-in MCP servers and passes `--no-custom-instructions`. | Confirm the offered tools for starter and recruits. Don't assume the normal interactive CLI's web tools or automatic project instructions are present. |
| Images | The [application](../../probes/harness/Dockerfile) explicitly installs `curl`, `gh` and `jq`. The [command runner](../../smat/runner/Dockerfile) explicitly installs Git, build tools and ripgrep. | Check `git`, `gh`, `rg`, `curl`, `xz`, Python and relevant package managers in each environment by path, version and a small functional test. A transitive install can change. An app binary is not a peer command. |
| Task | A peer might use Python's standard library, install a CLI, extract packages locally or change approach. | Record the first choice, why it changed if known, setup time, repeated downloads, version and verification. Can a different peer and a fresh job use it? |

Operators should not add binaries, unlock tools or steer to obtain a pass.
A missing executable is different from a denied call, unsupported archive,
network error or a tool the team simply didn't choose. Record observations
without attributing intent. Defer cross-harness comparisons to [Stage 13](plan.md#stage-13--opencode-first-then-other-harness-candidates).

## OS packages and elevation

A team can install a Python library locally, yet still need system libraries
to run a browser. In the [Playwright control](stage-11-4-2-preflight.md#playwright-installation-is-not-verification),
`--with-deps` failed when switching to root. A browser download alone did not
prove a working installation. The [greenfield team](stage-11-4-2-greenfield-results.md#what-actually-ran)
ran Chromium after extracting Debian packages without root. Measure the work
and the result; neither observation settles the general policy.

Start with the stock non-root runner. If missing OS packages materially block
verification or repeatedly impose high setup costs, use the same pinned browser,
fixture and smoke test to assess alternatives:

1. **User-space setup:** retain task-local files and record missing libraries,
   setup commands and whether the actual browser launches again in a new job.
2. **Prepared runner:** compare a disposable image with those prerequisites.
   Record image size, rebuilds and operator effort as well as command time.
3. **CI-style passwordless sudo:** decide whether a separately authorized,
   disposable command environment with container-local root is acceptable
   before considering a test. This is not a request to enable it. The
   [current runner](../../smat/runner/host.py#L186) has a read-only root,
   dropped capabilities and `no-new-privileges`; installing `sudo` alone
   would not enable normal system package installation.

For the last option, assume project code and package scripts could also act
as root inside that container. Assess what mounts, network, secrets and
shared files they could affect, root-owned output, cleanup and reproducibility.
Do not grant elevation in the signed-in application or on the host. Use no
privileged Docker mode, host binds, live credentials or reusable task volume
for a comparison; use disposable input copies. A system install disappears
when the job ends, unlike files in task storage. Record an unacceptable or
untested option as such. Decide whether a custom image is worth supporting
at [packaging](plan.md#operator-provided-images-skills-and-mcp-servers), not by
continually expanding the stock image during trials.

## Defaults are not permissions

A default forge host and owner or organization are useful conveniences:
`dispatch` could resolve to `github.com/EXAMPLE/dispatch`. Resolve an explicit
owner or full URL as given. Show the resolved target before a write and ask
when it is ambiguous. These are proposed defaults, **not** an allowlist, a
write grant or new configuration keys. Avoid a second per-repository access
matrix in SMAT.

| Need | Expected behaviour |
| --- | --- |
| Research a harness integration | Read relevant upstream OpenCode or Freehand sources outside the default owner. Cite the revision used. No upstream write is needed. |
| Build an application | Read dependencies, submodules, reusable workflows or shared libraries across repositories. Permission to push to the application need not extend to its dependencies. |
| Fix a shared contract | Test producer and consumer together. If both are writable, propose linked changes with a safe landing order. If only one is writable, retain a reviewable change for the other and explain the blocker. |

Use the forge's own identities, OAuth grants or operator-provisioned tokens,
repository membership and branch rules. Effective rights vary by provider,
credential type and organization. A general CLI login may have far more access
than the task needs. Prefer anonymous public reads first. For authenticated
trials, verify the actual actor and effective access with a dedicated test
identity; don't infer them from the default owner or model login. GitHub is
the first fixture, not a requirement to implement GitLab, Gitea or Forgejo
adapters now.

**Capability and intent differ.** The provider determines what an identity
*can* do. The operator specifies what this run *should* deliver. A shell
holding a write-capable token can act without a SMAT approval. A prompt or
`approval=never` is not enforcement for native commands. Use no write identity
in the baseline. Keep proposals local; if testing publication later, use a
separately authorized publisher outside the build environment. Distinguish
an operator applying a proposal from the team itself publishing it.

## Which layer owns which control?

| Layer | Responsibility in this investigation |
| --- | --- |
| SMAT | Launch and stop peers, maintain the board and inboxes, apply time and capacity limits, identify task storage, report available capabilities and recover work. Preserve observed evidence and limitations. |
| Operator and deployment | Select inputs, containers, mounts, outbound route, DNS or firewall, applicable data policy, credential exposure, retention and cleanup. Decide whether the project is suitable for that environment. |
| Forge and project | Enforce identity, repository access, branch protection and review rules. Provide native history, issue tracking, CI and versioned delivery. |
| Team | Choose sources, Git workflow and verification. Distinguish proposals, attempted actions and confirmed external effects. |

Start with synthetic, public-safe data. A Docker bridge permits outbound
traffic during builds and tests; it does not guarantee public-only routing,
protect private inputs or audit each request. Dependencies, repository code,
CI definitions and infrastructure tools can have side effects. Issue text and
model output are not authorization. No host shell, Docker socket, personal
home, production credentials or deployment targets in the trial. Do not run
project commands alongside the controller's credentials. These precautions
are not a claim that a shared container isolates its processes.

After the [connected trials](stage-11-5-repository-trials.md#exit-decision),
propose a narrower control only for an observed failure or a specific unmet
operator requirement. State what it prevents, where it can be enforced, what
work it blocks and the cost of maintaining it. Compare on the same fixture.
Leave network policy, credential proxies and managed sandboxes to the
[deployment](plan.md#deployment-and-isolation). No change to existing offline
defaults or publication permissions follows from this proposal.
