# Future controls: CLI usage and sandbox egress

Research notes, reviewed 2027-01-01 UTC. These are separate investigations,
not dependencies of the [technology selection comparison](stage-11-4-technology-selection.md#controlled-comparison).
No proxy, new credentials, cost accounting or shell networking enabled.

## Measuring direct CLI usage

[Harbor's Copilot CLI adapter](https://github.com/harbor-framework/harbor/blob/47efc985451cfd9f2a8708ad6162c3f999cecc41/src/harbor/agents/installed/copilot_cli.py)
(the benchmark framework, **not** our Harbor documentation fixture) supports
ACP. Distinguish its `acp_command` from its CLI usage-file path. The latter
feature-detects `--usage-output-file`, reads session-cumulative per-model
metrics and subtracts a saved baseline on resume. Do not assume ACP events
supply these totals. An offline `--help` check of SMAT's Copilot 1.0.129
image showed both flags; not evidence they work together, report on every
turn, or work for every provider.

For [Stage 12](plan.md#stage-12--package-install-and-operate-the-application)
probe the actual invocation and session lifetime with a scripted provider
before a separately approved login check. Compare normal exit, cancellation,
crash, retries and resume across concurrent peers. Check when the file is
flushed. Isolate snapshots per peer/session, parse only bounded known fields,
keep reported units and provenance, and deduplicate cumulative observations.
Missing, stale, reset or incomplete counters mean unknown coverage, not zero.
Do not infer past charges from job counts or sum cache reads twice.

Harbor distinguishes premium requests, token usage and priced `totalNanoAiu`
(1 billion per AI credit, USD 0.01 per credit in that adapter). Preserve
`aiCreditsStatus` and unpriced results. Verify conversion and subscription
semantics against the provider before presenting even an estimate. Report
per-model coverage; an estimate is neither an invoice nor a hard spend cap.
Repeat capability checks per harness/provider/version in Stage 13.

## Comparing egress boundaries

[Dispatch desk](stage-11-4-1-javascript.md#development-without-a-complete-lock)
reached the job ceiling and showed a second problem: tarballs alone did not
support new resolution. [Stage 11.4.2](stage-11-4-2-native-dependencies.md#exit-decision)
tested **native** npm and Go commands over an operator-approved Docker
bridge. The examples below describe external capabilities, not a checklist
for SMAT to implement. Separate package delivery from provider authentication:
public installation should need no model secrets.

- [Hermes Docker integration](https://hermesagent.com/docs/user-guide/egress/iron-proxy)
  with [iron-proxy](https://github.com/ironsh/iron-proxy/blob/86d9a2fc39753b48cc42ef8026b771fcdc233d7d/README.md)
  uses explicit HTTP(S) proxy settings, a trusted CA and scoped token
  substitution at a TLS-terminating proxy. Evaluate lowercase and uppercase
  proxy settings and CA support per client and version. They can guide
  cooperating package managers but **are not enforcement**. Compare with
  hostname-only/SNI filtering: no HTTP paths or header rewriting there.
  TLS interception adds a trusted key, sensitive logs and client compatibility
  costs. Public downloads need neither credential injection nor a new CA by default.
- **Separate proxy or installer.** Keep the agent and normal command jobs
  without direct internet. A truly networkless container cannot reach a TCP
  proxy without an explicit channel. Compare a brokered service with an
  isolated installer whose only permitted route is the proxy. Verify routing,
  DNS, denial behavior when unavailable, certificate trust, privacy, byte
  accounting, cache provenance and operator burden. A firewall does not grant
  root or supply OS libraries. Never silently fall back to direct access.
- [OpenShell](https://github.com/ai-openshell/openshell/blob/66bc6f56e4aaa73902925c3eb07178f7d7c55566/README.md)
  is a broader sandbox/runtime candidate, not a drop-in proxy setting. Compare
  whole-process filesystem, syscall, network and credential boundaries,
  kernel/platform requirements and operational cost in the
  [post-Stage 13 deployment investigation](plan.md#after-stage-13).

Recheck provider transports, streaming, redirects, CDNs, private registries,
protocol changes and package-manager behavior on upgrades. Distinguish what
SMAT verifies from what the deployment must enforce and audit independently.
