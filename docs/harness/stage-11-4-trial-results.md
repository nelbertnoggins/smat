# Stage 11.4 — Autonomous tooling trials

**In progress.** [Trial design](stage-11-4-autonomous-task-environments.md#three-live-trials) · [Scripted controls](stage-11-4-preflight.md) · [Roadmap](plan.md#stage-114--autonomous-task-environments)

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

## Interim decision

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
- The unfamiliar Go repository and language-neutral application are still
  pending. No live SDK result or Stage 11.4 exit decision yet.
