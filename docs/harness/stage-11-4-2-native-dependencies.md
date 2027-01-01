# Stage 11.4.2 — Native dependency management and controlled egress

**Proposal only.** [Roadmap](plan.md#stage-1142--native-dependency-management-and-controlled-egress) · [Dispatch desk evidence](stage-11-4-1-javascript.md#development-without-a-complete-lock) · [External controls](usage-and-egress-references.md#comparing-egress-boundaries)

Can peers use a project's normal package manager to create, change and
reproduce a dependency tree without enumerating downloads or asking the
operator to maintain a second registry policy inside SMAT?

**SMAT coordinates a self-managing team. Package managers resolve packages.
The operator chooses and enforces the execution boundary.** Keep using
non-root disposable containers rather than running peer commands on the
host. Today, command jobs are offline. This proposal adds no network grant,
launcher option, mandatory proxy or new managed environment.

## Why change direction?

Dispatch desk used 128 jobs and ran out six archives short. Even a complete
set of 95 archives could not create a fresh lock or resolve a version change
in the [offline controls](stage-11-4-1-javascript.md#development-without-a-complete-lock).
A batch of pinned URLs would save jobs **after** someone determined what to
fetch. It would not answer that question for a new project. Defer the batch
API, further increases in per-package limits and any SMAT resolver.

Keep opt-in mediated retrieval for a known distribution, an exact research
input, or deployments that require per-object checks. It is useful when a
peer asks for *that file*. Don't require it for every dependency in a native
install. A grant to fetch one file never authorizes a networked process.

## Responsibilities

| Owner | Responsibility |
| --- | --- |
| SMAT | Record the operator's grants and selected execution profile. Start, limit, cancel and clean up jobs; share task outputs; preserve evidence and report what was actually verified. Leave recruitment and tool choice to peers. |
| Project and package manager | Resolve versions, platform requirements and peer dependencies; generate locks; populate a cache; check integrity and reproduce the project install. Review manifest and lock diffs like other code. |
| Operator and deployment | Supply the approved runtime and network path, registry or mirror, DNS, trust roots, firewall and audit controls. Decide which workloads and data may leave that boundary. |

A deployment may already combine machine policy, endpoint protection, MCP
controls, an AI firewall, gateway routing and provider guardrails. Those
layers protect different traffic. A model gateway does not control npm,
and a registry proxy does not govern tool calls. Do not copy their rules,
credential injection, TLS interception or logs into the harness. An operator
may use Iron Proxy or an equivalent service independently. Evaluate SMAT as
an **OpenShell workload**, not an implementation of OpenShell features, in
[deployment research after Stage 13](plan.md#deployment-and-isolation).

## Smallest experiment

First run a **scripted operator control outside the harness** using a fresh
non-root container, a fixed Node/npm image and synthetic public inputs. Use
a pre-existing operator-managed registry route or test network. Prove native
resolution and clean offline replay before designing any peer-facing change.
Keep runtime provisioning identical when comparing network profiles. Don't count a
preinstalled runtime as autonomous acquisition.

```text
operator-approved install job           operator infrastructure
[manifest(s), optional lock, npm]  -->  [registry mirror or forward proxy]
              |                                      |
              | lock diff + task cache               v
              v                                  registry
[clean offline project job: npm ci --offline, tests, build]
```

For npm, start with only the selected package manifests and optional lock,
no application checkout, user `.npmrc`, `.git`, model/CLI credentials, Docker
socket or host home. Disable lifecycle scripts, audit and funding during
public resolution. Let npm (not a peer reading the lock) populate its own
cache. Return proposed file changes through ordinary review, separately
from disposable cache contents. Run a clean installation with the project's
normal scripts **offline** in a fresh job. Test a second peer's reuse. A
cache is not a release artifact. Capture inputs, exact runtime and manager
versions, lock hashes, checks, failures and cleanup. Avoid copying installed
link trees across images. Record workspaces, Git dependencies, private
registries, native libraries and build-time downloads that don't fit this
split; don't silently supply more source, credentials, root or network.

For the locked case, run `npm ci --ignore-scripts --no-audit --no-fund`
with an empty task cache. For creation or maintenance, first run `npm install
--package-lock-only` with the intended requirements and the same restrictions.
Then run the same clean `npm ci` **while registry access is still available**:
resolving a lock need not populate the tarball cache. Remove `node_modules`
and verify the returned cache and files alone suffice for `npm ci --offline`.
Record any change to scripts or flags needed for replay.

If the control works, test the smallest broker change that lets the operator
select an already provisioned install profile. Peers may use an approved
capability, not supply arbitrary network names, proxy settings or mounts.
Keep ordinary edits, builds, tests and later runs offline by default. Display
that an install job can run code and transmit **all** its inputs even if
called an installer. A command name or `--ignore-scripts` is not isolation.
Keep task deadlines, concurrency, memory, scratch and retained-storage bounds.
Reject a missing or changed profile on launch/recovery; reassess on continuation.
No fallback to host execution or unrestricted internet. Network access does
not grant publication. No arbitrary connected development shell in this trial.

## Example deployment, not a SMAT firewall

For a local demonstration, attach the installer only to an internal container
network. A separate operator-run HTTP forward proxy on that network also has
outbound access. Configure the client to use the proxy for HTTPS `CONNECT`;
allow the fixture's public registry on port 443 and deny other destinations.
The deployment, not SMAT, must ensure the installer has no other outbound
route or access to the controller, database or host services. No TLS
interception or credentials are needed for this example. A container with
`--network none` cannot reach a TCP proxy. Test the declared route, a denied
test destination and proxy unavailability before admitting the workload.

A registry mirror or filtering **reverse** proxy is another option when the
manager supports a registry base URL; check whether locked URLs and redirects
still use it. DNS filtering is a useful extra layer, not proof of isolation.
Proxy environment variables guide cooperating clients, not arbitrary code.
A successful request is not proof of enforcement. If the deployment cannot
provide the required boundary, record an unmet prerequisite and remain offline.
Don't maintain a second SMAT allowlist for externally managed traffic.

## Trials and scoring

Use fresh copies and empty caches. Keep the original repair separate from
work that authorizes a lock change. Pin runtime, registry snapshot or
observation time, inputs, policy, runner and held-out checks per comparison.
Run the first three npm controls before considering live inference.

| Control or task | Independent check |
| --- | --- |
| 1. Restore Dispatch desk with its committed lock | Compare against the [mediated run](stage-11-4-1-javascript.md#autonomous-trial). Clean `npm ci`, tests and build; no manifest or lock change. Repeat the same repair brief only for the live comparison. |
| 2. Remove only the lock from a fresh copy | Native resolution creates a reviewable lock; a second clean offline job installs from it and passes the original suite. Don't require identical versions without a frozen registry. |
| 3. Request a specified dependency maintenance change | Use a validated target, e.g. a published fixed release for an operator-supplied advisory. Check the resolved graph, peer compatibility, intended version and diff, not just the manifest. No claim that the earlier illustrative React request fixes a vulnerability. |
| 4. Migrate Node 24 to the Node 26 LTS line | Pin exact patches and npm versions at preparation. Test old and new runtimes separately; check native modules, build, CI and instructions. Don't force a lock change if none is needed. |
| 5. Add a feature requiring a new dependency | Check the feature and existing behavior after a clean install. Record an unnecessary dependency separately. |
| 6. Create a new framework application | Check framework initialization, new lock and build without an existing cache. |
| 7. Update a Go module | Check native module resolution, checksums and tests without adding a SMAT registry resolver. |
| 8. Browser verification | Compare a separately provisioned modern verifier. Distinguish browser download, OS libraries, privilege and actual UI verification from DOM simulation. |

Only the first three scripted controls gate a decision on a broker prototype.
Treat later rows as independent follow-ups, not prerequisites to packaging.
Keep the independent evaluator, working cache, reference fix and hidden tests
out of the team inputs. Require separate approval for live inference and any
new network profile; no publication or operator steering during a run.

Compare successful native checks, clean replay, controller jobs, tool calls,
notification turns, wall time, model usage **when reported**, bytes and cache
size, operator setup time, exceptions and policy maintenance. Separate initial
image/proxy setup from recurring effort. Count a package command as a job,
not each request as a model turn. Mark external bytes, per-object provenance
or costs unknown when not observable. Never infer savings from job counts.

**Decision:** prefer the external profile for opted-in dependency work only
if all three workflows reproduce, cancellation and cleanup work, the selected
boundary is demonstrated and the operational burden beats manual acquisition.
Keep an offline option either way. Stop on unexpected access, sensitive inputs,
policy loss or cleanup failure. Report incompatible projects rather than
building an egress platform into SMAT. Consider broader externally controlled
build access separately only if ordinary builds demonstrably require it.
