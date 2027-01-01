# Stage 11.4.2 — Native dependency management and controlled egress

**[Broker preflight](stage-11-4-2-preflight.md#broker-preflight), [autonomous repair](stage-11-4-2-dispatch-results.md), [new dependency](stage-11-4-2-feature-results.md), [greenfield app](stage-11-4-2-greenfield-results.md) and [Go update](stage-11-4-2-go-results.md) passed. Offline remains the default.** [Roadmap](plan.md#stage-1142--native-dependency-management-and-controlled-egress) · [Dispatch desk evidence](stage-11-4-1-javascript.md#development-without-a-complete-lock) · [External controls](usage-and-egress-references.md#comparing-egress-boundaries)

Can peers use a project's normal package manager to create, change and
reproduce a dependency tree without enumerating downloads or asking the
operator to maintain a second registry policy inside SMAT?

**SMAT coordinates a self-managing team. Package managers resolve packages.
The operator chooses and enforces the execution boundary.** Keep using
non-root disposable containers rather than running peer commands on the
host. Commands remain offline by default. The trial requires an explicit
[operator grant at both ends](#launching-the-experimental-profile). Neither a
proxy nor a managed sandbox is a prerequisite.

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

## Approved baseline: external Docker bridge

What can the team actually deliver with the operator's ordinary outbound
network access, without SMAT mediating package downloads? Compare outcomes,
not identical host privileges, credentials, tools or guaranteed reachability.

| Profile | Where commands run | Package path | Status |
| --- | --- | --- | --- |
| A — mediated | Offline stock runner | Peer selects each input through SMAT | [Measured baseline](stage-11-4-1-javascript.md#autonomous-trial) |
| B — direct bridge | Disposable non-root command containers with external access | Native tooling through the operator's network, with network DNS filtering; SMAT acquisition **off** | [Measured on Dispatch desk](stage-11-4-2-dispatch-results.md#comparison) |
| C — restricted installer | Connected installation only; ordinary jobs offline | Operator mirror or proxy, no SMAT package acquisition | Optional later comparison, not required for B |

Putting only the [application](../../bin/smat) on a bridge does not give peer
commands access. The [broker](../../smat/runner/host.py) independently uses
`--network=none` by default. For B, keep the application and database on their dedicated
service network. Attach disposable **execution jobs** to a separate user-defined
Docker bridge with outbound access, no published ports and no host networking.
Don't attach the jobs to the service network. Keep provider login and team
coordination in the application. Do not relabel a connected job as offline.

- **No mediated fallback.** Disable SMAT tooling acquisition, use no previously
  retained environments and disable separate public document/resource lookup.
  Start cold. Normal commands can fetch runtimes and use native tools directly;
  SMAT's per-file pins, allowlist, transfer budgets and receipts do not apply
  to this traffic. Keep team, job count, CPU and time limits. Use the existing
  environment budget (3 GiB RAM, 2 GiB scratch) for B and the
  [revised job PID ceiling](stage-11-4-2-preflight.md#measuring-job-pid-usage) of 4,096.
  Report these differences from A separately from the network change.
  Count commands, not individual native HTTP requests, against the job ceiling.
- **Network scope.** B permits outgoing connections during setup, builds and
  tests, not just during installation. The operator reports upstream DNS
  filtering. Verify the resolver path using an operator-approved DNS test or
  filter observation and a public registry request from a disposable job.
  Docker's embedded resolver address alone is not verification. Record what
  was observed without publishing private network details. If the expected
  route cannot be confirmed, stop and report that gap. No extra SMAT filter,
  proxy, alternate resolver or requirement to maintain a parallel allowlist.
- **Limits of the boundary.** DNS filtering is not destination enforcement.
  A bridge alone does not exclude host or LAN access, prevent disclosure or
  isolate peers on that bridge. Any networked process, including a lifecycle
  script, can transmit its inputs. Use only the synthetic public fixture, a
  dedicated temporary network and disposable non-root jobs. No user home,
  private registry settings, application secrets, agent credentials, Docker
  socket, privileged mode or published artifacts. Do not test against private
  services. Tear down the trial network and caches after evidence capture.

## Launching the experimental profile

Only for a dedicated deployment with **synthetic, public-safe inputs** and
an operator-verified network path. SMAT cannot classify a local repository
or stop commands sending its contents elsewhere. Use matching application
and host launcher versions, a trusted stock runner and an otherwise empty
trial home. Start the application as usual, **not** on the command bridge.
For the scripted check, the app and database used an internal network.

```sh
# Terminal 1, after smat up. Keep this broker in the foreground.
net=$(docker network create --driver bridge --label org.smat.experimental=bridge smat-trial-jobs)
printf '%s\n' "$net"  # use this full ID in terminal 2
bin/smat runner --experimental-bridge "$net"
```

```sh
# Terminal 2. Set net to the full ID printed above. This scripted provider
# exercises launch and recovery, not npm or inference. Use a clean config.
bin/smat start --provider scripted --execution isolated --approval never \
  --experimental-bridge "$net" 'Scripted launch check'
# Inspect summary and export; stop any active trial and wait for cleanup.
bin/smat down
docker network rm "$net"
```

The broker requires an empty labelled local external bridge at startup.
It checks the ID and properties before each job and the actual attachment
before sending the checkout. Keep other containers off it throughout. The
broker serves **one** profile. An offline grant cannot use a connected broker
or vice versa. A missing, busy or mismatched broker does not grant fallback.
The run flag is available on `start`, `continue` and process `run`, not in
TOML, `chat` or the peer tool schema. It requires isolated execution, local
inputs and no public lookup, tooling grants, remote refresh or manual publication.
`--network offline` refers only to document lookup; it does **not** turn off
an explicit bridge. SMAT destination filters do not govern shell traffic.

Check `workbench.network`, `bridge` and `runner` in the summary. Each command
receipt has `command_profile` (grant); `command_network` is the broker report
on completion or timeout. A missing report, e.g. on cancellation, is **not**
evidence the command had no network. Acquisition receipts are not commands.
Resume and recovery require the original image and network ID, not a new
bridge of the same name. If permanently lost, stop the run. If no supervisor
remains, `recover` with the original provider/profile can finish cleanup in
`stopping` without that network; an operator stop is not a successful task
exit. Continuation is a new run and requires an explicit new grant. To use
ordinary isolated execution again, restart with `bin/smat runner` alone.

## Run order

1. **Scripted preflight, no model calls.** Start with trials 1–3 below on B
   outside the harness. Pin the evaluator's Node 24.19.0/npm 11.17.0 pair for
   comparison with the [four offline controls](stage-11-4-1-javascript.md#development-without-a-complete-lock).
   Use fresh containers and caches. Do not count this runtime as agent-acquired.
   Test normal `npm ci`, `npm test` and `npm run build` on the synthetic project.
   For creation or updates, use native npm to resolve first; review the resulting
   diff. Run `npm ci` while connected to populate the cache; lock generation
   alone need not download archives. Record lifecycle scripts and all exceptions.
2. **Independent replay.** Move only the selected files and task cache into a
   fresh network-disabled job. Remove `node_modules`; require `npm ci --offline`,
   tests and build. Separately score connected success and offline replay.
   Check the browser independently, not by substituting the operator's browser
   into the team runner. A cache is not a release artifact.
3. **Harness preflight.** If the controls justify it, prototype the smallest
   opt-in broker change on a trial branch. Only the operator selects a profile;
   no arbitrary network names, proxy settings or mounts from peers. Show the
   effective network for each job. Test cancellation, teardown, missing network,
   offline defaults, resume and fresh continuation with a scripted provider.
   Reject a missing or changed profile; never silently switch routes or grant
   access on another run. Verify acquisition is disabled, not just unused.
4. **Autonomous comparison, subject to separate inference approval.** Start
   from the stock ARM64 runner without Node, npm or a prefetched package cache.
   Preserve the original project revision, product requirements, tests, model,
   effort, team limits (1 starter, 6 concurrent, 12 cumulative), 60-minute
   window and 128 jobs. Record image hashes and any unavoidable differences.
   Use the same repair brief **except** replace the two sentences authorizing
   mediated acquisition and requiring offline jobs with the following:

   > Public tooling downloads and normal project commands, including installation,
   > builds and tests, may use the configured external network in disposable
   > jobs. SMAT-mediated acquisition is disabled.

   Keep the no-vendoring, no-prebuilt-output and no-publication conditions.
   Record the revised brief hash separately. Do not prescribe a package manager
   workflow, recruitment or browser strategy. Track runtime bootstrap and
   whether fresh jobs can reuse tools or must fetch them again. No operator
   steering. Score actual verification against A, not just the final patch.

## Optional restricted installer comparison

If justified after B, compare a narrower profile C on the same inputs. Give
only selected manifests and the optional lock to a dedicated connected job.
Disable lifecycle scripts, funding and audit during resolution. Return proposed
file changes for review separately from the task cache. Restore a clean project
and run normal scripts, builds and tests offline. Record missing prerequisites,
workspaces, Git dependencies, native libraries and build-time downloads that
don't fit this split. Don't quietly widen the grant. C is not evidence about
B and is not included in the approval for B.

## Example deployment, not a SMAT firewall

For a local demonstration of C, attach the installer only to an internal container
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
| 1. Restore Dispatch desk with its committed lock | Compare against the [mediated run](stage-11-4-1-javascript.md#autonomous-trial). Clean `npm ci`, tests and build; no manifest or lock change. Use the network-adjusted brief only for the live comparison. |
| 2. Remove only the lock from a fresh copy | Native resolution creates a reviewable lock; a second clean offline job installs from it and passes the original suite. Don't require identical versions without a frozen registry. |
| 3. Request a specified dependency maintenance change | Use a validated target, e.g. a published fixed release for an operator-supplied advisory. Check the resolved graph, peer compatibility, intended version and diff, not just the manifest. No claim that the earlier illustrative React request fixes a vulnerability. |
| 4. Migrate Node 24 to the Node 26 LTS line | Pin exact patches and npm versions at preparation. Test old and new runtimes separately; check native modules, build, CI and instructions. Don't force a lock change if none is needed. |
| 5. Add a feature requiring a new dependency | [CSV export passed](stage-11-4-2-feature-results.md): one exact production dependency, unchanged existing versions, reproducible build and 20 independent browser downloads. The brief required a library; unnecessary additions were not tested. |
| 6. Create a new framework application | [Kit check passed](stage-11-4-2-greenfield-results.md): empty repository to React and Vite, captured npm lock, 15 tests, Chromium and two matching offline builds. |
| 7. Update a Go module | [Shiftbook passed](stage-11-4-2-go-results.md): direct and indirect upgrades, all four checksums verified, matching offline build and a regression test sensitive to rollback. |
| 8. Browser verification | [Scripted control](stage-11-4-2-preflight.md#playwright-installation-is-not-verification): browser-only download succeeded; launches needed both system libraries and PID headroom. Keep operator and team verification separate. |

Only the first three scripted controls gate a decision on a broker prototype.
Treat later rows as independent follow-ups, not prerequisites to packaging.
Keep the independent evaluator, working cache, reference fix and hidden tests
out of the team inputs. Approval for the bridge does not authorize live
inference, another network profile, publication or private workloads.

Compare successful native checks, clean replay, controller jobs, tool calls,
notification turns, wall time, model usage **when reported**, bytes and cache
size, operator setup time, exceptions and policy maintenance. Report peak
processes **including threads**, denied creations and telemetry coverage by
job type, including failed jobs. Separate initial image/proxy setup from
recurring effort. Count a package command as a job,
not each request as a model turn. Mark external bytes, per-object provenance
or costs unknown when not observable. Never infer savings from job counts.

**Decision:** B measures what the team can do with ordinary external access,
not whether that access is acceptable for arbitrary projects. Report whether
it removes the blockers, the trade-off in visibility and which work actually
needed connectivity. Recommend an opt-in profile only if all three workflows
reproduce, cancellation and cleanup work and operational burden improves.
Keep offline as the default. Stop on unexpected access, sensitive inputs,
policy loss or cleanup failure. Report incompatible projects rather than
building an egress platform into SMAT.
