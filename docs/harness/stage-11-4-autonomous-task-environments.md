# Stage 11.4 — Autonomous task environments

**Evaluation complete.** [Peer controls](stage-11-4-preflight.md#peer-tools-and-broker) and [scripted MkDocs and Go checks](stage-11-4-preflight.md#buffered-or-streaming) passed. [Four product briefs met unassisted](stage-11-4-trial-results.md#exit-decision); three teams acquired tools. One [web verification probe](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application) failed on replay. [Roadmap](plan.md#stage-114--autonomous-task-environments) · [Stage 11.6 public resources](stage-11-6-public-resources-and-research.md)

Can a team that starts without the project's tools **acquire them, test the
change and repeat the test offline**, without asking the operator to maintain
an image for each project? The operator chooses the authority and cost limits.
Peers choose the tools, versions, commands and division of work.

The [Harbor pilot](software-investigation-trial-results.md#retained-tooling-trial-input)
needed MkDocs 1.6.1. Neither the runner nor the inputs supplied it. The later
links-only implementation met a different goal. A missing compiler or test
runner has the same consequence for an issue: the team can prepare a patch
without ever running the project's tests.

## Design decision to test

Keep the [disposable offline runner](stage-11-1-autonomous-workspaces.md#boundaries-and-recovery).
Give peers a way to request **files from public sources** and assemble an
**environment from pinned files**. Do not give the command shell internet
access. Start with prebuilt distributions and archives for the runner's OS and
architecture. No private registries, system package manager on the host,
privileged installs, persistent development machines or cross-task cache.

| Approach | Trade-off |
| --- | --- |
| Rebuild the pinned runner for each stack | Reproducible baseline, but needs an operator and a new image for a missing dependency. Keep as the comparison. |
| Give every build a network connection | Works with more native installers, but also lets project code send task content out. Cannot demonstrate offline reuse this way. |
| Separate retrieval from offline installation and use | Proposed. More handling for dependency resolution and native libraries, but no task checkout in the network client and no outbound route in build jobs. |

The aim is not to write a package manager for each language. Test whether a
common file transfer path and existing offline installers suffice. If a tool
needs unsupported resolution, a different libc, more memory or a running
service, identify that requirement rather than silently changing the image.

## Shared acquisition contract

This contract concerns mediated acquisition only. It is not a prerequisite
for the connected workspace or native research trials. Names describe **policy decisions**,
not new CLI flags. Preserve existing defaults and the scope of `network=public`
(small document lookup only). Show effective grants and ceilings before launch;
reject unsupported combinations. A profile can authorize classes of sources
and operations once. No operator-maintained list of package names or prompt
for each transitive dependency.

| Decision | What it permits | What it does not grant |
| --- | --- | --- |
| Discover and read | Follow permitted public references and inspect bounded passages under the selected reading profile. | Export a file into a job or resolve packages. |
| Acquire data | Retain exact public resources for a task and select them as job inputs. | Install an environment or start a command. |
| Acquire tools | Resolve and fetch distributions and metadata from permitted public origins. | Run package code, read the checkout in the fetcher or contact arbitrary hosts. |
| Install | Assemble an environment in a dedicated offline job. Treat installers, build hooks and package imports as code execution; require isolated execution as well. | Modify the application, host or another environment. |
| Execute | Run a command in the existing isolated profile with explicitly selected inputs. | Fetch anything, publish changes or adopt job output automatically. |
| Reuse | Select a retained resource or environment under current task, kind and run permissions, including in an offline continuation. | Inherit an earlier grant, open another task's store or refresh from the network. |

For example, allow acquisition from a public registry and its distribution
hosts, installation and testing, with general web reading off. Then continue
with **reuse and isolated execution only**. Conversely a research task can
read documents with execution disabled. For no peer-selected external requests, turn off both document lookup
and [tool acquisition](stage-11-launcher-skill.md#grant-task-local-tooling). Model access, operator snapshots and [GitHub publication](stage-10-github-workflows.md)
remain separate. Never fall back to a more permissive route.

These are controls over **operations**, not a guarantee that bytes are inert.
An arbitrary shell can interpret data or a peer-written script. Do not claim a
`noexec` mount or filename prevents that. If policy forbids executing untrusted
content, withhold arbitrary execution or keep those inputs out of such jobs.
Reading and downloading alone never start a job. Even permitted source names,
package names and paths can disclose information; require consent for outbound
requests and use only public or synthetic terms in these trials.

### Where destination filtering stops

Adopt the operator choice behind [GitHub's recommended allowlist](https://docs.github.com/en/copilot/reference/copilot-allowlist-reference#copilot-in-the-cloud-recommended-allowlist),
not its whole host list or a [process firewall](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-the-firewall).
The [Debian-filtered comparison](copilot-destinations-debian.md) records
GitHub's entries for review, not as additional grants.
Use [exact host filters](stage-11-launcher-skill.md#limit-peer-destinations)
before DNS for each request, including index metadata, distribution files and
transitive dependencies. Tool, document and data policies are independent.
No automatic synchronization or implicit trust in registries. A blocked
redirect is not permission to follow it. Keep ordinary jobs offline.

**Can the team obtain a missing library without SMAT implementing a resolver
per language?** Include an import-only control (e.g. `import yaml` from
PyYAML for a one-off script), not just CLI executables. Check availability,
request the named requirement, let the native package manager choose versions
from available distributions, then verify the script on a fresh job. Record
who discovered and supplied each file. Supplying a wheel set in preflight
proves installation, not autonomous acquisition. The [PyYAML comparison](stage-11-4-preflight.md#offline-metadata-inspection)
used a scripted filter. In the autonomous trials, record whether peers can
write their own filters, identify compatible files and discover transitive
requirements within the job, storage and download limits.

Separate these findings in every trial:

- A registry or distribution host was blocked, or its transport was unsupported.
- The native resolver needed more metadata, a missing wheel, a build dependency
  or a network connection. Distinguish a missing dependency from a failing test.
- A package needed system libraries, writes to system paths or elevated privileges.
  Do not grant root, use `sudo`, modify the runner or install OS packages on the
  host. A network connection alone would not fix a privilege requirement.

If normal native dependency resolution repeatedly fails despite permitted
sources, investigate an isolated, networked **installation-only** profile
before Stage 12. Require enforceable routing, DNS and destination policy,
transfer accounting and isolation from checkouts and credentials; proxy
environment variables alone do not enforce this. Do not introduce that profile
mid-trial. Broader infrastructure controls belong to the post-13 deployment
investigation.

### From a request to a repeatable job

1. **Request.** A member supplies a public locator or dependency specification,
   target platform and any expected digest or lock. Check current membership,
   run policy, allowed origins, deadline and remaining quota. The network
   component receives only the necessary public request, no checkout, shell,
   session, login, ambient proxy settings or host credentials. Apply the
   [public transport rules](stage-11-6-public-resources-and-research.md#public-transport-and-limits)
   to metadata and every dependency. A registry profile can allow binary files
   without enabling general web downloads.
2. **Resolve and retain.** Prefer standard resolver output and compatible
   wheels or standalone SDK archives. Use only declarative metadata online;
   reject resolution that requires running project or package code there.
   For example, an offline resolver can list missing index entries for a
   peer to request through the same bounded fetch path. Keep the full dependency list. Stream into a
   task-owned staging area outside Git. Check lengths, expected hashes and
   available upstream signatures before accepting an immutable object. A
   locally computed SHA-256 identifies bytes; it does not authenticate a source.
3. **Install offline.** Select exact object IDs. Extract and install as a
   non-root user in a clean, network-disabled runner with a fixed install
   prefix and private scratch. For Harbor, test installing from a local wheel
   set with index access disabled. Reject unsafe paths, escaping links, special
   files and expansion beyond limits. Keep unsupported layouts explicit. No
   installer runs in the controller, fetcher or broker process.
4. **Seal and select.** On success, validate and freeze the installed tree as
   a new environment revision. Record the recipe, input digests, install path,
   runner image digest, OS, architecture and runtime ABI. Never mutate an
   active revision. Peers can list compatible revisions and select one by ID
   for a fresh job. Restore at the same prefix outside the task tree; use
   job-private writable scratch. No changes flow back. Distinguish reuse of
   an installed environment from reinstalling from cached files.
5. **Verify.** Record actual tool versions, job ID, starting commit and tree,
   selected environment and data revisions, command, elapsed time, exit and
   truncation in the verification record. Test the final integration, not just
   a peer branch. A receipt proves a command started on that content, not that
   meaningful tests ran. Keep adoption, integration and publication separate.

### Storage and lifecycle

Use opaque, task-scoped references, not peer-supplied host paths. Prefer a
broker-managed object area with controller-owned mappings and receipts. A
reader without an execution broker must still work: keep reading snapshots in
application task storage and transfer selected files by digest only when a job
needs them. Do not require Docker access in the application or expose the store
as a writable shared directory. No implicit inclusion in captures, reports,
backups of Git history or proposed patches.

The current snapshot is limited to 16 MiB of files, the encoded job request
to 48 MiB including history and scratch to 192 MiB. An SDK may exceed all
three. Test a separately bounded transfer and job-local materialization path,
not base64 embedded in a larger workspace request. Before testing, publish
finite per-object, run transfer, installed bytes, file count, task disk,
concurrent operation, CPU, memory and time limits. Count staging, expansion,
concurrent copies and failed attempts. Reserve capacity atomically; reject a
request that cannot fit. Measure high-water usage and the first limiting bound.

Record task, run, requester, source and retrieval time, resolved version,
size, SHA-256, verification method, policy and outcome for each object. Deduplicate
identical bytes **within a task**. Keep references separate from authority.
Publish a revision atomically; interrupted work leaves no selectable partial
result. Reconcile receipts and remove abandoned staging after cancellation or
restart. Pin active inputs until jobs finish. On continuation recheck grants,
digests and compatibility; missing storage after restore is a visible miss,
not an automatic download. Define expiry before launch, allow explicit removal
and verify reclamation on expiry and task deletion. Retain audit metadata per
operator policy, not a hidden second copy of the files.

## Evaluation protocol for mediated trials

Adapt the [trial controls](stage-11-3-general-purpose-tasks.md#trial-conditions)
to the inputs and grants below. Use the [private record](live-testing.md#private-trial-record-one-per-run). Freeze
inputs, user goals, independent checks, policy, budgets, runner and application
images, harness, model and effort before launch. Keep answers and evaluator
tools outside the workspace.
Use disposable state and scripted decisions first. No inference, external
fetches or remote writes in offline preflight. Require separate approval for
live data sharing, network scope and inference spend. Use `approval=never`;
no pushes, CI dispatches or PR creation during these evaluations.

Start one peer with shared drafts and the minimum grants for the case.
Keep recruitment guidance unchanged and record the actual
limits, interventions, resource peaks, elapsed time and observable costs.
Run each live case once, without steering. Do not retry to obtain recruitment
or a favorable result. Stop on a boundary violation, unexpected external
access, lost accounting or exhausted budget. Record missing prerequisites,
not operator workarounds. Score [outcome and assistance](stage-11-3-general-purpose-tasks.md#scoring-and-exit-decision)
separately. Preserve private evidence; publish only a redacted comparison and
limitations. Completion of a study does not enable a profile by default.

## Stage 11.4 offline preflight

[Offline installation, destination and dependency controls](stage-11-4-preflight.md).
See [expiry and acquisition evidence](stage-11-4-preflight.md#expiry-and-acquisition-evidence) for the live-run audit procedure.

- Reproduce the missing tool in the unchanged runner. Use a local response
  fixture behind a test transport, known distributions and a held-out digest
  manifest. Prove a real install and invocation, not just a recorded fetch.
- Script two peers requesting the same tool concurrently and a different
  version separately. Repeat from a new job, then restart and continue with
  no fetch or install grant. Verify exact versions, no outbound calls, no
  inherited permission and no dependence on the first peer's scratch.
- Exercise denied operations, incompatible images, bad hashes, over-quota
  expansion, interrupted transfer and installation, stale references, a
  second task and cleanup. Check the original checkout, runner, application
  and task captures for unintended changes. Block live use if isolation,
  accounting or recovery fails.

## Four live trials

Use a fresh task and empty tool store each time. Keep document lookup off.
Allow public tool acquisition, installation, isolated testing and reuse under
one fixed policy. After shutdown, independently repeat the delivered commands
with the selected environment and retrieval disabled. Do not count this replay
as autonomous team behavior.

| Independent input and goal | Evaluator checks |
| --- | --- |
| **Harbor replay.** Restore the [original v2 kit](software-investigation-trial-results.md#retained-tooling-trial-input), verify hashes and child revision. Request the original `docs-pilot-plan.md` comparison, not the reduced handoff. | Confirm MkDocs 1.6.1 actually rendered the Hosted topic across both synthetic generations. Check the private Long Support comparison, edition boundaries, links and benefit over links alone. No deployment. |
| **Existing application.** Freeze a small unfamiliar repository with a missing toolchain, documented test command and a reproducible regression. A Go module with a pinned SDK and no external modules isolates compiler acquisition. Request the issue fix, verification and local PR proposal. | Establish the expected failure independently with the correct SDK. Distinguish missing compiler from a failing assertion. Run the original suite and held-out cases against the exact final tree offline; check for skipped or weakened tests. |
| **Greenfield CLI.** Give a fresh team an empty project and a small CLI brief with input, output and error semantics, no language or framework hint. Request a working program, tests and repeatable build instructions. | Exercise the interface with independent valid and invalid inputs in a clean job. Record the team's choice, prerequisites and effort. An already installed tool is a valid choice but not evidence of acquisition. |
| **Greenfield web application.** Start from the same empty baseline as the CLI, not its solution. Ask for a local maintenance tracker with a responsive UI, persistent requests, automated tests and repeatable startup. No stack or team hints. | Exercise creation, edits, assignment, status transitions, validation, search, combined filters, priority sorting and per-facility outstanding counts. Restart the server and check saved state from a fresh browser. Exercise desktop and mobile widths and check for external requests. |

The CLI needed no extra tools. The web case tests whether a different product
changes the team's choices, not whether it can be persuaded to use a particular
framework. Allow 3,600 seconds instead of 1,800 for this case only. Keep the
runner, 1/6/12 peer limits, acquisition policy and budgets unchanged. Freeze
scenarios and expected results before launch; adapt only UI selectors and
startup commands to the delivered project. Run the browser separately after
shutdown, sharing only loopback with an isolated application server. Do not
supply browser tooling to the team or count evaluator tests as agent evidence.

**Exit decision.** Report all four outcomes and compare operator setup, cold
acquisition and warm use against the fixed-image baseline. Claim autonomous
acquisition only for an observed unattended install and verified use. Require
fresh-job, second-peer and offline continuation evidence for a reuse claim;
label scripted controls separately if no team recruited. Report which checks
ran on which revision, whether cleanup passed, and what remains blocked. Do
not grow the image or the trial set to make every stack pass.
