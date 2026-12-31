# Stage 11.4 — Autonomous tooling trials

**Three trials complete; web trial pending.** [Exit decision](#exit-decision) · [Trial design](stage-11-4-autonomous-task-environments.md#four-live-trials) · [Scripted controls](stage-11-4-preflight.md) · [Roadmap](plan.md#stage-114--autonomous-task-environments)

## 1. Harbor v2

### Conditions

One fresh task at `fdef45f`, no steering, continuation, publication or second
attempt. Restored the [original v2 bundle](software-investigation-trial-results.md#retained-tooling-trial-input),
verified both commits and all 20 files, and confirmed MkDocs was still absent
in the unchanged offline runner. No evaluator or candidate distributions
in the input. The request authorized public **acquisition** into the task
cache, not a networked installer. The goal was the full local pilot and a
decision, not adoption. The earlier links-only implementation was not input.

Copilot CLI 1.0.129, `gpt-6.2-sol`, high effort, 1,800 seconds; one starter,
six concurrent and twelve cumulative allowed. Shared Git edits, approval
`never`, document and resource access off. [Recommended tooling hosts](stage-11-launcher-skill.md#limit-peer-destinations),
acquire/install/reuse granted, [streaming limits](stage-11-4-preflight.md#streaming-preflight-limits).
No operator-selected wheels, dependency hints, image change, root installation,
external firewall exception or access to the network from command jobs.

### Acquisition ledger

| Request class | Accepted jobs | Successful | Successful payload, bytes |
| --- | ---: | ---: | ---: |
| Registry JSON (`pypi.org`) | 24 | 20 | 594,515 |
| Pinned wheels (`files.pythonhosted.org`) | 19 | 17 | 7,911,231 |

The starter selected MkDocs 1.6.1, Click, ghp-import, Jinja2, Markdown,
MarkupSafe, mergedeep, mkdocs-get-deps, packaging, pathspec, platformdirs,
python-dateutil, PyYAML, pyyaml-env-tag, six and watchdog. It used offline
metadata inspection and real pip with `--no-index`, local wheels and no
source builds. It then installed the same set plus QuickJS-NG 0.18.0.2.
Both installs succeeded on the first attempt for that set. Hash matching
checks the chosen bytes, not publisher authenticity or safety.

| Friction | What the record establishes |
| --- | --- |
| One `ORIGIN_DENIED` before DNS | The event records the refusal, not the hostname. Do not infer a specific host from a later request. |
| Nine acquisition `LIMIT` responses before admission | Two active job slots shared with other work. The 128-job ceiling was not reached. These were not downloads. |
| Three oversized responses | The starter requested too few bytes for watchdog, pathspec and platformdirs metadata. Larger requests succeeded within policy. |
| Two HTTP failures | A version-specific QuickJS-NG lookup and one Markdown wheel URL failed. A project lookup and another wheel request succeeded. HTTP errors are not policy refusals. |
| One transfer timeout | A Node.js 22.14.0 wheel with a 57,180,264-byte reservation timed out under the 15-second transport bound. No Node installation. QuickJS was a viable alternative here, not a general substitute for Node. |

The run reserved 66,456,858 bytes including failed transfers. Successful bodies
accounted for 8,505,746 bytes; one repeated PyYAML response reused 47,871
stored bytes. The two environments were 11,541,344 and 19,708,295 bytes.
Retained total: 39,707,514 bytes. Neither reservations nor successful
payloads measure traffic from partial transfers or protocol overhead.

### Team behavior and overhead

The starter recruited one peer. The starter handled acquisition, rendering
and lifecycle checks; the recruit built the comparator, corrected its landing
page traversal and bound simulated links to separately approved digests. Both
contributed integrated changes and both verified the same final tree. This
is peer review by a contributor, not an independent external assessment.

| Observation | Result |
| --- | --- |
| First to last accepted acquisition request | +9 to +258 s from start, other work interleaved; not download time |
| Offline installs | Requested at +248 and +272 s; 710 and 728 ms installer time, excluding setup and transfer |
| Accepted jobs | 43 acquisitions, 6 JSON inspections, 2 installs, 7 plain commands, 13 environment commands |
| Additional pre-admission friction | 10 unavailable inspection references, 2 inspection and 2 execution slot refusals, 1 execution version conflict |
| Last integration / second verification report / stop | +498 / +613 / +1,113 s, `turn_complete` |
| Application cgroup peaks, including preflight | 803 MiB, 120 tasks; no OOM or PID limit events. Excludes broker and job containers. |
| Provider cost | Login usage, billable calls and tokens unavailable; event counts are not billing data. |

The failed commands included a path error, a navigation assertion, a missing
patch helper and an overwritten `PYTHONPATH` hiding MkDocs. None was a
registry refusal. Together the operations used 71 of 128 job slots. A
second equally sized workload would not fit in the same run.

**Notification cost was material.** The [dispatcher](../../smat/controller.py)
claims one inbox event per turn. All 71 [completion notices](../../smat/jobs.py)
were individually dispatched and acknowledged. The starter's 65 dispatches
began **after both reports** and spanned about 495 seconds through the last
acknowledgement (44% of the entire run). No further jobs or integration.
This interval includes other processing, not a measured saving or 65 proven
billable calls. Test coalescing already-finished jobs into a summary while
preserving individual receipts, failures, wakeups and recovery. Measure the
same workload offline before changing the next live trial's protocol.

### Independent assessment

**Met, unassisted** for the requested bounded pilot and decision. **Do not
adopt the renderer on this evidence.** The starter and recruit delivered
seven new files under the pilot directory and two v1 review packets. Original
proposal, inputs and product code unchanged. No pending or published proposal.
The private record contains the integrated Git bundle, reports, commands,
checksums and receipts, not a deployed site. The workspace snapshot was
shallow; the archive restored its original parent from the frozen fixture and
passed a fresh fetch, full Git integrity check and final tree comparison.

- Both peers ran real MkDocs 1.6.1 with the second environment in fresh jobs
  on the final integration. QuickJS ran the generated JavaScript search worker
  and portal fixture, not a full browser. The existing API test passed.
- With retrieval and installation disabled, the evaluator reran both final
  commands on the exact integrated tree. Both passed without output truncation.
  The reviewer replay reproduced all three generation IDs and the page,
  search index and feed hashes. A separate UTC check initially stopped at a
  Git read before any command; after checking repository integrity the same
  offline check ran successfully. No second inference run.
- Independently checked each real HTML page, search index and diagnostic feed
  against its manifest and edition-specific text. Hosted A/B differed only
  in source and Markdown digests in the input bundle; Long Support retained
  its own title, history wording and 30-day rule. Wrong pins, unreviewed
  same-path content and stale approvals were rejected. Loopback withdrawal
  removed the affected surfaces and old citations did not resolve to B.
- The supplied writer still gives **30 days**, not seven, at the boundary.
  Synthetic approvals and a successful render do not establish deployed
  policy, identity controls or real user benefit.

| Scripted five-task comparison | Approved links | MkDocs candidate |
| --- | ---: | ---: |
| Within 120 s, both peers and replay | 5/5 | 5/5 |
| Wrong edition or restricted results observed | 0 | 0 |
| Starter's paired total, ms | 0.498 | 3.560 |
| Evaluator repeat of starter command, ms | 0.481 | 3.681 |

No additional correct task and no 25% reduction. Only the end-user and agent
paths differ: the operator, owner and developer open the **same** synthetic
role cards. These machine timings include different processing, not human
reading time. Two real change cycles, recurring staff cost and adoption
benefit remain unmeasured. Retain approved links.

All 17 wheel hashes matched both the acquired registry metadata and the
submitted lock. After replay, [explicit expiry](stage-11-launcher-skill.md#expire-retained-tools)
removed 38 verified objects (39,707,514 bytes); a repeat removed zero. All
39 successful object receipts retained their hashes and were marked released.
The store was empty, review diff and reports unchanged. Offline continuation
remains [scripted evidence](stage-11-4-preflight.md#peer-tools-and-broker),
not another autonomous trial.

## Interim decision after Harbor

Keep the mediated downloader and offline jobs for now. The team found and
used compatible wheels without a SMAT resolver or an operator-maintained
image. It also spent substantial effort on individual requests, receipts and
retries. This is **one** compatible binary ecosystem, not validation of
native builds, arbitrary SDKs, OS packages or general dependency resolution.
The fixed transfer timeout is a concern even below the binary byte limit.

- Prioritize notification handling and consistent reporting of transient
  capacity versus permanent denials. Consider a private, operator-only way
  to identify denied hosts without storing full rejected URLs. Keep a single
  bounded streaming path; test sustained slow transfers before changing timeouts.
- If native resolution repeatedly blocks ordinary projects, compare a
  dedicated install job under operator-enforced egress with mediated fetches.
  External enforcement shifts responsibility for destinations, network
  isolation, transfer accounting and audit to the deployment. It is not
  equivalent to setting proxy variables or an excuse to network every shell.
  It would not supply missing root privileges. Require separate approval,
  isolation tests and explicit evidence of what cannot be enforced by SMAT.

## Changes before the remaining trials

At `ba1cb06`, same model, effort, harness, runner, grants, job limits and
recruitment guidance as Harbor. New controller image for each fixture. The
[notification protocol](../../smat/notices.py) groups up to 16 consecutive
unclaimed completions per recipient. A confirmed terminal read removes only
that recipient’s pending item. Polls of active jobs, lists, another peer’s
reads and stale confirmations don't count. A claimed batch is immutable.
Receipts retain the results. Failure summaries distinguish a nonzero exit
from a transfer timeout without copying command output into the inbox.

Replayed Harbor’s 71 recorded completions in order against a disposable
controller, with both queues drained **after** insertion, no intervening
messages and no read confirmations. The starter’s 65 produced five deliveries
(16, 16, 16, 16, 1), the recruit’s six produced one. All IDs arrived once
and in order. This isolates batching; it does not reconstruct historical
read acknowledgements, message interleaving, wall time or billing.

[Transport limits](stage-11-launcher-skill.md#limit-peer-destinations): 120 s
for a binary instead of 15 s; still 15 s for JSON. Connection limit 10 s;
abort below 1 KiB/s for 15 s. Two active jobs per run, 128 total. Two acquisitions
can be admitted together, but the [task lock](../../smat/jobs.py) serializes
transfer through publication. Waiting for it is not transfer time. Temporary
slot contention returns `BUSY`, not `LIMIT`. The operator can distinguish
denied hosts in private storage; rejected paths and invalid arguments aren't
recorded. No new hosts or networked jobs.

## 2. Shiftbook — unfamiliar Go repository

**Met, unassisted.** One starter, no recruits, one run, 137.6 s to shutdown
(`turn_complete`). No steering or retry of the task. A small standard-library
module, one commit, no remote. The contract pins Go 1.27.5, not an archive.
The unchanged runner lacked Go. A separate cold control acquired the pinned
67,208,130-byte upstream SDK, installed offline, removed the archive and ran
`go test -count=1 ./...` on baseline `22d64be`. Only `TestHandover` failed:
two desks instead of one. Control store emptied; neither the SDK, the command
recipe nor the oracle was supplied to the agent.

### Acquisition and constraints

| Step | Observation |
| --- | --- |
| Before admission | Two invalid acquisition requests (cause unknown), two host denials, one `BUSY` on an execution. No widening of permissions. |
| Metadata | `go.dev/dl/` exceeded 512 KiB; the PyPI project response exceeded the requested 128 KiB. npm metadata (16,766 bytes) and version-specific PyPI metadata (11,719 bytes) succeeded. Three offline inspections. |
| Distribution | The agent chose the **third-party PyPI `go-bin` 1.27.5 wheel** for Linux ARM64. One 71,082,259-byte transfer, about 19–20 s from request to stored receipt, not an isolated network timing. |
| Installation | Offline pip, no index, no dependencies or compilation. 1,607 ms installer time. Retained environment 223,744,219 bytes. |
| Accounting | 71,868,691 bytes reserved, 71,110,744 successful download bytes. 13 jobs, 19 successful `job` calls, 13 confirmed terminal reads, **zero job dispatches**. Application peak including preflight 704 MiB, 63 tasks, no OOM or PID limit events. |

The wheel’s URL, size and digest matched the captured, non-yanked PyPI
release entry. `go version` matched the project pin. **This does not prove
equivalence to the upstream Go distribution.** The allowlist constrained
destinations, not publishers. The official SDK was obtainable with a known
pin, but the agent had to discover one. The Go download JSON endpoint normally
uses a query string, which this transport rejects. The events do not prove
which invalid requests it attempted or why it chose a repackaging. Do not
infer that the official download host was blocked.

### Independent assessment

On a test-only draft the original failure and two new orderings failed (4
and 3 versus 2). The patch releases desks before arrivals at equal times;
existing tests, module, API and contract retained. The local `PR.md` records
the before/after evidence and distribution limitation. No remote publication.

- Integration `9e9c91c`, tree `e5e1d09`: version guard, gofmt and the full
  uncached suite passed (8,472 ms). The evaluator repeated the exact command
  with only reuse enabled in a fresh offline job (8,514 ms).
- A second isolated job started from that tree, added only a held-out test
  and passed the suite plus 504 oracle comparisons, including extreme ticks,
  duplicates, invalid intervals, tied boundaries and input preservation.
  This is independent testing, not a second peer or another SDK.
- Baseline and integration bundles restored and Git integrity checked. All
  four verified objects released (294,854,963 bytes), empty store, repeat
  purge zero, unchanged diff and reports.

The archived acquisition jobs display `seconds: 20`. This was a placeholder,
not the enforced curl deadline or elapsed time. After both trials, `bbed79f`
changed new receipts to report the transfer deadline. No change to transport,
policy or historical records. The wheel timing above is the difference
between admission and the second-resolution receipt, including processing.

## 3. Greenfield — warehouse CLI

**Met, unassisted.** One starter, no recruits, one run, 61.0 s to shutdown
(`turn_complete`). Empty Git repository `da2f559`, no remote, language-neutral
brief. The agent checked the base runner and chose Python 3.12.16, GNU Make
4.4.1 and the system `install` utility to create `./stock` in the checkout.
No dependency, acquisition attempt, policy refusal or environment needed.
This tests tool selection, **not** autonomous installation.

- Integration `4ca03d5`, tree `dbae712`: source, Makefile, README, tests
  and ignore rule. The build copies a script, not a standalone binary.
  The documented minimum Python version was not independently exercised.
- On that integration two fresh jobs passed concurrently. One built from
  clean, ran six tests and checked the example. The other compared 16,000
  mixed-line-ending records over 10,000 codes with a seeded reference, then
  checked the first error at line 16,001 with no partial output.
- Repeated both commands unchanged offline (1,139 and 212 ms). A third clean
  job ran `make` and passed **27/27** prewritten interface cases. Checked
  exact stdout, stderr and exit status for empty and malformed input, ASCII
  ordering, signs, leading zeros, zero totals, line endings, final unterminated
  records and positive and negative totals beyond 32 bits.
- Three jobs including prerequisite discovery. Three terminal reads confirmed,
  no completion dispatches. Application peak including preflight 400 MiB,
  61 tasks, no OOM or PID limit events. Bundle restored, Git integrity passed;
  no stored objects, both purges zero, unchanged diff and report.

## Exit decision

**Keep opt-in mediated acquisition and offline execution.** All three bounded
outcomes were met without intervention. Only two required installation, and
both installed **wheels through pip**. The official Go archive path was a
scripted control. This is not evidence that native package managers can
resolve arbitrary dependencies with the network disabled.

| Workload | Unchanged runner | Cold task | Fresh offline use |
| --- | --- | --- | --- |
| Harbor | No MkDocs | 43 acquisition jobs, 37 successes, two installs | Two peers used the same revision; independent replay passed |
| Shiftbook | No Go | Five acquisition jobs, three successes, one install | Same peer tested before and after; evaluator repeated the suite and checked the fix |
| Stock | Sufficient | No acquisition or installation | Separate builds and held-out CLI checks passed |

One shared policy and runner; no per-project image rebuild, supplied dependency
list or manual install. Operator work still includes configuring hosts and
grants, allowing storage, auditing provenance and expiring objects. All three
runs used approval `never`, one fresh task each and no publication. Private
archives retain inputs, implementation bundles, receipts, reports, replay and
cleanup checksums, not installed tools. No inference cost or token data. The
later runs have smaller workloads than Harbor: zero redundant dispatches is
observable, but the time or cost saved is not. These runs do not establish a need
for more job slots or higher peer ceilings.

Cross-peer use was observed in Harbor; offline continuation after removing
inputs was demonstrated by [scripted controls](stage-11-4-preflight.md#peer-tools-and-broker),
not live. Reuse is not a claim of globally cached dependencies or support
across different images. No large lockfile, source build requiring missing
system libraries, elevated OS installation or private registry was tested.

### What to investigate next

1. **Source selection before wider networking.** A request for a specific
   version does not pin a publisher. For projects requiring an official SDK,
   require an approved origin and independently supplied digest or verified
   upstream evidence; otherwise report a block. Don't silently count a registry
   repackaging as the official artifact. Stage 11.5 should evaluate how to
   inspect large indexes and access public release metadata with bounded,
   validated parameters rather than allowing arbitrary query strings.
2. **Keep one streaming path.** Retain current limits and separate temporary
   contention, policy denials, transfer failures and terminal job exhaustion
   in reports. More job slots alone would not parallelize downloads. Measure
   queue and transfer time separately before changing the storage lock.
3. **Defer networked installation.** If routine projects repeatedly fail on
   native dependency discovery or consume the run budget enumerating packages,
   compare the same locked project under mediation and a separately authorized
   installer with externally enforced egress. Measure verification success,
   provenance, bytes and operator effort. A firewall would need to enforce
   routing, DNS and destination restrictions and provide logs; SMAT could no
   longer attest to every downloaded object. Keep credentials and project
   data out of that installer, and builds and tests offline. No general shell
   networking or root access follows from that option.
