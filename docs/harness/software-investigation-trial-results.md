# Stage 11.2 — Software investigation and handoff results

**In progress.** SMAT produced an investigation and a reviewable design.
Neither user acceptance nor implementation from the handoff has been tested.
This record covers one documentation problem, not a general success rate.

| [Experiment](stage-11-2-software-investigation.md#five-experiments) | Outcome | Evidence delivered |
| --- | --- | --- |
| 1. Investigate · start A | Met, unassisted | Comparison and executable evidence appendix, both v1 |
| 2. Design · continue A | Met, unassisted | Blueprint, five audience examples and pilot plan, all v1 |
| 3. Challenge · start B | Pending | Independent review of the five reports |
| 4. Revise · continue A | Pending | Requires B's note and approval for another run |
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

App figures are container high-water marks, including startup and control
checks. Runs 1 and 2 shared a container. No waits, wakes, retirements, failed
launches, peer-capacity pressure, CPU throttling, OOM events or PID denials
were observed. No operator steering or requests for help. Live database and
job peaks, provider throttling, usage and cost are unknown.

**Manual delivery:** on this read-only input the CLI summary and export gave
metadata, not report bodies. The evaluator used the application catalog to
retrieve the originals and checked versions and SHA-256 hashes against the
export. A user-facing download independent of the input mount would remove
this step. Private records and assessments are not part of the transfer.
