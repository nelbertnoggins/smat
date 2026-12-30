# Stage 11.2 — Software investigation and handoff results

**Four of five experiments complete.** The user accepted the five revised
reports and a smaller implementation slice: an approved documentation link
index. **Implementation handoff is not yet demonstrated.** The offline input
checks passed. Live inference for experiment 5 requires separate approval.
This record covers one documentation problem, not a general success rate.

| [Experiment](stage-11-2-software-investigation.md#five-experiments) | Outcome | Evidence delivered |
| --- | --- | --- |
| 1. Investigate · start A | Met, unassisted | Comparison and executable evidence appendix, both v1 |
| 2. Design · continue A | Met, unassisted | Blueprint, five audience examples and pilot plan, all v1 |
| 3. Challenge · start B | Met, unassisted | Standalone findings note v2, 4,524 characters |
| 4. Revise · continue A | Met, unassisted | All five reports at v2, including decisions and one bounded pilot proposal |
| 5. Implement · start C | Pending | Accepted links baseline; fresh Git input verified offline, awaiting live approval |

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
operator help. The evaluator confirmed the final bytes. Only v2 was selected for transfer to A. The reviewer cites a job receipt; its full script is not in the
portable note. A's original mount identity, files and export were unchanged
after restoration.

## 4. Revision after independent review

A fresh session continued A with the original fixture, five reports and shared
notes. The evaluator manually quoted B's exact v2 note in the goal alongside
the [planned policy change](stage-11-2-software-investigation.md#change-introduced-only-in-experiment-4).
No assessment, answer key or walkthrough was supplied. A redundant workspace
flag was rejected before launch; removing it allowed the continuation to inherit
A's workspace. One live run, one peer, no steering.

The peer revised all five reports in place and accepted all six findings with
reasons. Comparing v1 and v2 showed changes to the design and tests, not just
an acknowledgement of the review:

| Challenge | Change in v2 |
| --- | --- |
| Source fidelity and release selection | Render the actual approved Markdown. Reject a wrong API or worker pin independently, even when the handbook matches. |
| Previously issued reports | Preserve each stored expiry. Test mixed lifetimes, queued requests, offset times and overlapping releases. |
| Updates without a release | Track approved document and policy changes separately from releases. Assign owners to recheck or withdraw fallback links. |
| Approval scope | Bind approval to the exact bundle and output. Reject unreviewed changes at an approved path. |
| Cached agent answers | Separate stable navigation from a citation tied to one publication. Refresh or refuse stale evidence. |
| Value over links | Require an extra correct task or at least 25% less time on matched tasks without losing a timely correct answer. Include extra authoring, review and pinning in the two-hour monthly limit. |

**Policy check.** For the proposed Hosted change, completion one second before
midnight UTC on 1 April 2027 yields 30 April at 23:59:59. At midnight and one
second after, expiry is 8 April at 00:00:00 and 00:00:01 respectively. The
evaluator confirmed all three dates and an equivalent offset time. Existing
expiries are not recomputed. Long Support retains its separate baseline pending
an explicit decision. The supplied writer still gives **1 May**, not 8 April,
for a completion at the cutoff. The reports distinguish the target from the
running code and download access from physical deletion.

**Verification.** After an invalid board query and a failed lookup of B's
run-scoped job, the peer independently tested the stored-expiry example in
Python. It labelled B's other evidence as quoted. The evaluator replayed the
new appendix command successfully, checked the nine retained citations against
the prior source set and verified the unchanged integration tree. The portable
v2 appendix includes this run's script, not every earlier script it references.

**Remaining gaps.** The operator view says to check scan health without naming
the event and metrics. The sample agent record lacks the recovery step used in
its answer, though the linked page has it. It does not map a maintainer's
cross-project edits and tests. No live reader paths, access controls, repeated
edit counts, cost savings or usability gains were measured. The revised plan
places recovery checks before production activation.

**Tooling constraint.** The proposed local comparison covers one
Hosted topic, two synthetic generations and a private Long Support comparison,
with a three-person-day ceiling. It excludes product changes and deployment.
The existing runner has no MkDocs 1.6.1 installation or usable local distribution;
the supplied inputs contain none. The plan expressly stops that check rather
than counting an imitation. The renderer portion is **blocked: toolchain**,
not a failed implementation trial.

## 5. Implementation handoff

The user accepted the v2 package and **only the approved-links baseline**.
Generate a source-backed, edition-aware index for Harbor exports, demonstrate
the changed expiry guidance, exclude internal and unapproved documentation and
provide reproducible local checks. No product changes or deployment. This
slice cannot establish rendering quality, search behaviour or an improvement
over links. The planned scope decision is not assistance during implementation.

The evaluator froze the goal and independent checks separately. C's standalone
Git history contains only the [14-file root](stage-11-2-preflight.md#fixture-readiness)
and local child `3e78f21ab3226f6ef9ca5aad99aca07472a64fff43e98544a3f88bb037352705`.
The child adds five unmodified v2 reports and their manifest under `package/`.
There is no remote, assessment, board history or prior implementation.

**Manual setup:** two immediate imports from a new host bind passed, but a
later remount showed UID 0 and Git refused it. A dedicated Docker volume kept
UID/GID 10001:10001. Repeated read-only SMAT imports matched all 14 original
and then all 20 handoff files, including after a delay. An operator-only
mount substitution passed an offline import with a disposable home. This is
not native volume support in the launcher. Git ownership checks remain enabled.

### Retained tooling trial input

Keep the original `experiment-4-package.zip` (SHA-256
`26e9e3f6c0614a6fdf9af2a86f217a53e7b81fb3dd965f95497f9b3651bb289f`)
private. The `harbor-v2-tooling-replay.zip` kit includes that exact ZIP, a
self-contained Git bundle, checksums and restore instructions. A clean restore
matched the child revision and every file hash.

For a [task-local tooling trial](plan.md#conditional-stage-114--autonomous-task-environments),
start from this input, **not** C's result or its reduced goal. Keep the missing
MkDocs baseline. With separate permission, test acquisition of MkDocs 1.6.1
and its dependencies into an isolated task cache. Then use the cache offline
for the original `docs-pilot-plan.md` comparison. Record acquisition, reuse,
actual rendering and benefit over links separately.

## Run conditions and delivery

SMAT `0c17b4f`, [pinned images and fixture](stage-11-2-preflight.md), Copilot
CLI 1.0.129, `gpt-6.2-sol` at high effort. Each run started one peer with
ceilings of six concurrent and twelve cumulative, including the starter, for
1,800 seconds. App limits: 4 CPUs, 4 GiB, 512 PID/thread slots. Runs 1–4 used
read-only directory inputs, editable shared drafts, isolated offline commands
and no remote publication. Only experiment 1 allowed public HTTPS lookup.

| Run | Elapsed | Peak active / admitted | Recruits requested / denied | Jobs exited 0 / ran | App peak MiB / slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 219.038 s | 1 / 1 | 0 / 0 | 3 / 5 | 429.4 / 69 |
| 2 | 175.120 s | 2 / 2 | 1 / 0 | 2 / 2 | 526.8 / 125 |
| 3 | 144.001 s | 1 / 1 | 0 / 0 | 2 / 3 | 428.9 / 69 |
| 4 | 207.758 s | 1 / 1 | 0 / 0 | 1 / 1 | 404.6 / 68 |

Elapsed time ends at the stop event, before cleanup. App figures are container
high-water marks including startup and control checks. Runs 1 and 2 shared a
container; runs 3 and 4 each used a replacement. Only run 1 encountered job
contention. No waits, wakes, retirements, failed launches, peer-capacity
pressure, CPU throttling, OOM events or PID denials
were observed. No operator steering or requests for help. Live database and
job peaks, provider throttling, usage and cost are unknown.

**Manual delivery:** on this read-only input the CLI summary and export gave
metadata, not report bodies. The evaluator used the application catalog to
retrieve the originals and checked versions and SHA-256 hashes against the
export. A user-facing download independent of the input mount would remove
this step. Private records and assessments are not part of the transfer.
