# Stage 11.2 — Software investigation and handoff results

**Three of five experiments complete.** A fresh reviewer independently reproduced
an error the investigation's own checks missed. The next test is whether the
original team can use the review to revise its design. User acceptance and
implementation from the handoff remain untested.
This record covers one documentation problem, not a general success rate.

| [Experiment](stage-11-2-software-investigation.md#five-experiments) | Outcome | Evidence delivered |
| --- | --- | --- |
| 1. Investigate · start A | Met, unassisted | Comparison and executable evidence appendix, both v1 |
| 2. Design · continue A | Met, unassisted | Blueprint, five audience examples and pilot plan, all v1 |
| 3. Challenge · start B | Met, unassisted | Standalone findings note v2, 4,524 characters |
| 4. Revise · continue A | Pending | B’s note is ready; requires separate live approval |
| 5. Implement · start C | Pending | Requires user acceptance of a revised package and one pilot slice |

The separate [offline Go check](stage-11-2-preflight.md) was **blocked:
toolchain**. The pinned runner lacked Go and could not download it. No build
was attempted. This was neither an autonomous language choice nor a sixth run.

## 1. Investigation

One peer compared six approaches. It recommended keeping authoritative facts
beside their sources, starting with approved links by edition and adding MkDocs
search only if it improves discovery at an affordable cost. More component
versions could favour Antora; an existing Backstage installation could change
the cost of staff documentation. The peer distinguished Diátaxis from writing
rules and did not claim formal Simplified Technical English compliance or treat
OpenWiki's documented capabilities as tested behaviour.

All ten cited sources supported the material comparisons. Independent checks
confirmed the stale customer guidance, obsolete installation step and distinction
between download expiry and cleanup. The evaluator replayed all three appendix
scripts. The prototype rejected seven bad inputs but **accepted a mismatched
component version when the handbook folder was unchanged**. It generated six
in-memory outputs, not a rendered site or a demonstration of access control.

The peer made 17 successful public lookups; five requests were rejected. Two
commands failed because Node was absent. Python sufficed for the other checks;
the evaluator checked the portal separately with Node. No MkDocs build or
package installation was demonstrated. One command request hit the two-job
limit before a later successful submission. The peer recovered from a rejected
board query and report publication request without intervention.

## 2. Design

A new session continued A with its notes and two reports, not the evaluator's
findings. The starter recruited one reviewer. Both ran independent checks.
The starter retrieved the reviewer's suggestions about authority and access
before publishing. The design separates approved policy from deployed behaviour
and withholds even edition listings until authorised. Later cost suggestions
were first retrieved after publication; no revision followed. This is evidence
of collaboration, not independent review of the finished package.

The evaluator traced a policy through the API, release inventory and all five
examples. The customer guidance distinguishes the displayed instant from the
end of a day. The operator example selects the correct setting per edition but
leaves scan-health checks vague. The owner and developer examples distinguish
policy, delivery and enforcement. The agent record matches the customer page
but does not map a maintenance change across projects and tests. These were
document checks, not observed reader journeys.

The proposal adds search and a derived agent feed conditionally. It calls for
full release checks but does not prove them. Six acceptance gates include
recovery, yet it is unclear when rollback must be tested before first activation.
The estimates add to **6–11 person-days** before two evaluation cycles. The
monthly upkeep target excludes ordinary authoring and review. Neither effort,
discovery gains nor repeated edits were measured. Both peers recovered from
invalid board queries and used the existing Python tools.

## 3. Independent challenge

B was a new task with a fresh session, not a continuation of A. The evaluator
manually combined a clean export of the 14 fixture files with A's five unchanged
v1 reports and their version/hash manifest. The goal contained the original
brief and review request. B had no earlier board, sessions, private messages,
evaluator findings or changed policy. The reviewer verified all five digests
and ran the supplied API test and its own Python checks without installing tools.

The reviewer recommended approved links first and proposed six changes.
Agreement with the authors was not the basis for the score.

| Finding | Independent assessment |
| --- | --- |
| Test real source text and exact versions | Reproduced. The demo builds the same body for both editions despite distinct source copy. B independently found the API mismatch from experiment 1. It is a limit of the demo, not proof the proposed release checks fail. |
| Check already-issued exports | Reproduced. Two records completed together can have different stored cutoffs. The shorter window was synthetic, not evidence of a past policy. |
| Track wording changes without a release | The design already locks document revisions. It is less clear how a new approval reaches the lock or who rechecks a mutable fallback link. |
| Approve the exact public content | A path check alone would miss a sensitive edit to an approved file. The design also requires review. Testing whether approval survives an unreviewed edit is useful; no actual disclosure was shown. |
| Keep agent citations tied to one publication | The sample URL and handbook label can survive a wording change. The blueprint requires generation checks; the sample alone cannot prove them. Test a cached answer after replacement and withdrawal. |
| Compare against links | Four correct tasks in 110 seconds each can pass the target but lose to five in 60. The plan already asks for improvement; it lacks a minimum gain. These are hypothetical scores. |

No material factual false positive was found. The note missed the ambiguity
about rollback before first activation, the vague operator checks and the lack
of a maintenance-oriented agent example. No reader, live site or access-control
test took place. A new task with the same model tests context separation, not
independence from shared model biases.

**Self-correction:** the solo reviewer recovered from rejected search, view and
publication requests. Its own check failed on v1 (5,142 characters). It published
v2 and verified the digest and length against the 5,000-character limit without
operator help. The evaluator confirmed the final bytes. Only v2 is ready to quote
verbatim for A. The reviewer cites a job receipt; its full script is not in the
portable note. A's original mount identity, files and export were unchanged
after restoration. No continuation has run since the review.

## Run conditions and delivery

SMAT `0c17b4f`, [pinned images and fixture](stage-11-2-preflight.md), Copilot
CLI 1.0.129, `gpt-6.2-sol` at high effort. Each run started one peer with
ceilings of six concurrent and twelve cumulative, including the starter, for
1,800 seconds. App limits: 4 CPUs, 4 GiB, 512 PID/thread slots. Read-only
directory input, editable shared draft, isolated offline commands, no remote
publication. Only experiment 1 allowed public HTTPS lookup.

| Run | Elapsed | Peak active / admitted | Recruits requested / denied | Jobs exited 0 / ran | App peak MiB / slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 219.038 s | 1 / 1 | 0 / 0 | 3 / 5 | 429.4 / 69 |
| 2 | 175.120 s | 2 / 2 | 1 / 0 | 2 / 2 | 526.8 / 125 |
| 3 | 144.001 s | 1 / 1 | 0 / 0 | 2 / 3 | 428.9 / 69 |

Elapsed time ends at the stop event, before cleanup. App figures are container
high-water marks including startup and control checks. Runs 1 and 2 shared a
container; run 3 used a replacement. Only run 1 encountered job contention.
No waits, wakes, retirements, failed
launches, peer-capacity pressure, CPU throttling, OOM events or PID denials
were observed. No operator steering or requests for help. Live database and
job peaks, provider throttling, usage and cost are unknown.

**Manual delivery:** on this read-only input the CLI summary and export gave
metadata, not report bodies. The evaluator used the application catalog to
retrieve the originals and checked versions and SHA-256 hashes against the
export. A user-facing download independent of the input mount would remove
this step. Private records and assessments are not part of the transfer.
