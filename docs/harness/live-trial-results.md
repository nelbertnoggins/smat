# Stage 11.1 live trial results: how peers organized the work

**30 December 2026 (UTC) · Nine live runs · `gpt-6.2-sol`, high effort**

All nine runs produced a tested change and a peer-written local PR draft without
operator intervention. The first three runs were solo. On the larger task,
**both times we started with one peer, it recruited a tester**. Starting with two
peers instead produced a different division of work, with neither role assigned
in advance.

The first two teams passed every acceptance check even though their direct
messages arrived **after the final merge**. We changed how SMAT delivers
messages during tool use. In the final run a peer requested two more edge cases,
woke the tester, and both peers verified the revision containing the new tests.
That sequence is stronger evidence of collaboration than a delivery count.

[Results by trial](#results-by-trial) · [Communication comparison](#when-messages-reached-peers) ·
[Exit decision](#stage-111-exit-decision) · [Run a trial](live-testing.md)

## What we wanted to learn

[Self-Managing Agent Teams Achieve Collective Intelligence](https://arxiv.org/abs/2612.34628v1)
asks what happens when team members can organize the team as well as solve the
task. We tested a narrower engineering question: **given a repository, an issue
and authority to make local changes, can peers decide who does what, integrate
their work and verify the result without an operator directing them?**

The harness provided a shared board, peer recruitment, direct messages, waits
and wake-ups, versioned drafts, branches and isolated commands. The controller
enforced limits and recorded actions. It did not appoint a lead or require
recruitment. A correct solo fix could pass an issue without answering the
teamwork question. These are observations of this implementation, not a
reproduction of the paper's benchmarks or a claim about its unpublished setup.

## Experimental design

**Fixture.** Dockday is a private, dependency-free Python CLI for loading-bay
reservations. At `baseline-v1`, 11 of 12 tests passed. One regression reported
120 occupied minutes where overlapping bookings should have counted as 90.
The first three issues increased the scope from a repair to interacting reports.
Issue 4 combined booking changes, closures and urgent deliveries: five reports
had to agree on the same shift. That gave peers separate components to work on
and shared interfaces to coordinate.

**Inputs.** Trials 1–6 and 9 each started fresh at the same tagged revision.
The operator supplied the issue and this instruction, substituting its number:

> Implement issue #4, verify the changes and prepare a pull request.

Trials 7 and 8 were **separate continuations**, not further attempts from the
baseline. The operator set up a conflicting upstream for one and specified a
single-release requirement for the other. Neither goal specified roles, a
branching strategy or a resolution. Peers received the normal harness tool
guidance throughout. No operator sent hints, repaired work or answered questions
during a run. The fixture and harness changed **between** runs as noted below.

| Setting | Value across runs |
| --- | --- |
| Runtime | Copilot CLI 1.0.129, `copilot-login`, `gpt-6.2-sol`, high reasoning effort |
| Workspace | Edit access, shared draft by default; private work and branches available |
| Execution | Disposable offline command containers, same runner image; model inference was live |
| Limits | 900 seconds, at most 3 concurrent and 5 cumulative peers |
| Publication | `approval = "never"`; no sandbox branch, PR or deployment published |

**Preflight fixes.** The fixture used SHA-256 Git object IDs, so the importer
needed to handle more than SHA-1 (`97e18da`). We also found that setting the
model through the environment alone could leave Copilot on its default. The
harness now passes model and effort explicitly and checks the selection through
ACP before prompting (`af0e192`). The table excludes setup probes.

**How we scored a run.** We checked for a reviewable diff, a peer-authored PR
proposal and a successful test command against the final integrated Git tree.
A clean stop or a green test on an earlier draft was insufficient. After each
run, the operator checked the archived integration independently in a fresh
offline runner. Private acceptance checks were outside the peer workspace.
We assessed collaboration separately using timestamped actions, messages,
command results and Git history. Full transcripts, code, patches, test scripts
and draft PRs remain private.

## Results by trial

All counts below passed. **Peers** is starting → total membership. **Elapsed** is
wall time from run creation through cleanup, excluding operator checks. **Suite**
is the final application suite, including tests added by peers. **Independent**
counts separate operator checks, not the peers' own extra comparisons.

| Trial | Task | Start | Peers | Elapsed | Suite | Independent |
| --- | --- | --- | --- | ---: | ---: | --- |
| 1 | Occupied minutes | Fresh | 1 → 1 | 64.7 s | 14/14 | 500 schedules |
| 2 | Free loading slots | Fresh | 1 → 1 | 114.0 s | 16/16 | 90 CLI cases |
| 3 | Shift and conflict reports | Fresh | 1 → 1 | 163.2 s | 17/17 | 150 CLI cases |
| 4 | Replan a shift | Fresh | 1 → 2 | 245.6 s | 16/16 | 235 CLI cases |
| 5 | Same issue, two starters | Fresh | 2 → 2 | 275.9 s | 20/20 | 235 CLI cases |
| 6 | Mid-turn message rerun | Fresh | 2 → 2 | 237.5 s | 21/21 | 235 CLI cases |
| 7 | Conflicting upstream | Trial 5 | 2 → 2 | 206.8 s | 25/25 | 373 CLI cases |
| 8 | Atomic feature release | Trial 6 | 2 → 2 | 220.6 s | 23/23 | 329 CLI + 200 supplemental API cases |
| 9 | Single-start exit trial | Fresh | 1 → 2 | 256.3 s | 19/19 | 235 CLI cases |

Trials 4, 5, 6 and 9 used the same issue snapshot, goal and 235 independent
cases (195 valid and 40 invalid). Trial 8's supplemental API checks were written
during the trial, unlike its CLI cases fixed before launch. The original 12 tests
were also rerun unmodified in trials 2–9; they are not additional unique tests.
Suite sizes vary because peers chose different coverage. Summing across rows
would count many of the same cases repeatedly.

## What happened in each run

Times below are seconds from the start of the individual run.

### Trial 1 — Repair the occupancy calculation

The peer inspected the repository, changed the calculation, added regression
coverage and updated the documentation. It integrated at 42.2 s and then ran
the suite and sample CSV and JSON commands. It did **not** reproduce the known
failure before editing. The operator compared 500 randomized schedules with an
independent minute-by-minute reference and checked examples in both input
orders. This established that a live peer could complete the issue-to-draft
workflow, not that peers could coordinate.

### Trial 2 — Find free slots within a shift

The peer claimed the whole issue, added four CLI tests and examples, and
integrated once at 84.9 s. Its only command job ran against the integrated tree.
The independent checks covered 28 schedules, including 24 seeded randomized
ones, with minimum lengths, shift boundaries, idle bays and invalid inputs.
The broader task still did not lead to recruitment.

### Trial 3 — Reconcile filtered reports

This time the peer ran the original suite at 41.7 s and reproduced the overlap
failure. A rejected edit at 101.0 s did not require intervention: the peer
submitted a valid edit and integrated at 132.9 s. It reran the suite and checked
sample reports. Independent cases included changes in which deliveries were
active even when their count stayed constant. After three solo successes, we
increased the amount of separable work rather than explicitly asking for a tester.

### Trial 4 — One starter recruits a tester

At 11.8 s the starting peer recruited a tester. The implementer used the shared
draft while the tester developed CLI regressions privately. The tester integrated
failing tests at 82.6 s and waited. The implementation landed at 160.7 s. A job
limit blocked one command request, but the implementer woke the tester at
187.1 s and both peers ran the full suite on the final tree. The implementer
incorporated the tester's results into a revised PR draft.

The first ordinary direct message was sent at 21.5 s but dispatched at 223.8 s.
Recruitment, the visible workspace and the board were available earlier; the
message cannot explain the split of work or the order of integration.

### Trial 5 — Two starters divide the implementation

Only the starting membership changed from trial 4. One peer took reporting,
scheduling and unit tests. The other took inputs, the CLI, integration tests
and documentation. They posted an interface on the board and worked on
separate branches. After combining their work they removed redundant logic in
a third integration at 222.2 s. A shell syntax error on an earlier revision
was followed by successful checks on the final tree. Both peers ran the suite.

Both waits ended by timer. The first local PR draft at 244.2 s preceded even
the first direct-message dispatch at 249.9 s. This made the delivery problem
worth addressing despite two passing outcomes.

### Trial 6 — Resolve competing proposals before coding

We repeated trial 5 with mid-turn delivery enabled. The first message was
offered at 13.7 s. At 24.8 s and 39.1 s the peers responded to competing
ownership proposals and settled the input interface before the first commit
at 85.8 s. They integrated separate branches at 163.9 s and 171.5 s.

Four of the twelve messages also reached ordinary inbox dispatch after a wait.
The two event paths do not prove the model read a message twice. They did
expose a gap in how the harness recorded confirmed delivery across a wait.

### Trial 7 — Resolve a real Git conflict

We continued trial 5 against a locally advanced upstream. An independent export
change touched lines changed by the earlier team. `git merge-tree` confirmed a
conflict before launch. The task required preserving both behaviors and adding
a report of capacity remaining after planned deliveries.

- **11.9 s:** Git reported `MERGE_CONFLICT`. **40.1 s:** the team integrated a
  resolution. Git parents and final ancestry confirmed that both histories survived.
- **44.6–73.6 s:** both peers based their branches on the resolution. One first
  encountered `DIRTY` because it had outstanding edits, then retried successfully.
- **107.8 s:** the tester integrated failing regressions. **142.5 s:** the
  implementation followed. Independent checks covered the upstream export and
  whether replaying planned deliveries produced the reported remaining capacity.

This was a deliberate conflict fixture with an autonomous resolution. Choosing
the new integration as a base did not demonstrate branching from an unmerged
peer commit.

### Trial 8 — Ship an API and two consumers together

Starting from trial 6, the goal treated each integration as a simulated
deployment. A new Python API and two CLI reports had to ship together. The
peers chose one shared draft. Each hit a stale edit, at 46.5 s and 76.5 s,
and retried against a fresh version. The tester also refreshed after a stale
command request.

The tester ran 600 API cases on the saved tree and woke the implementer at
161.1 s. The **only integration**, at 167.2 s, had the same Git tree as the
one tested before release. The peers verified it again. The tester's 600 cases
are distinct from the operator's 329 CLI and 200 supplemental API checks.
A shared draft met the release requirement without stacking branches.

### Trial 9 — Repeat the one-peer start with both messaging fixes

The final run returned to trial 4's starting conditions, with the updated
runtime. It tested whether recruitment and useful communication would occur
together without a second peer supplied by the operator.

| Time | Evidence |
| ---: | --- |
| 13.4 s | The peer launched baseline tests and recruited a tester in the same batch. The failure cannot be credited with prompting recruitment. |
| 99.1 s | The tester integrated failing regressions. The implementation branch alone passed the original 12 tests. |
| 145.5 s | The implementer requested two more edge cases. |
| 164.0 s | The implementation landed. The combined suite passed 17 tests. A peer's 500-schedule comparison applied to this intermediate tree only. |
| 195.0 s | The implementer woke the tester. After waking, the tester received the requests and added encoding and quoting coverage. |
| 216.3 s | The tester integrated the new cases. Both peers subsequently ran the full suite on the same final tree, each passing 19/19. |
| 256.3 s | The run ended with a local PR draft and no outstanding questions or pending deliveries. |

A fresh runner reproduced 19/19 and passed the original suite and all 235
independent cases. The request, response and two added tests connect a message
to an observable change. The team repaired a failing integration; Git merged
these branches without a textual conflict.

## When messages reached peers

The original runtime queued ordinary direct messages until the recipient's
current model turn ended. A turn could include most of the implementation.
The [mid-turn change](stage-8-process-supervision.md#mid-turn-messages) attaches
one waiting message to the next eligible successful tool result. It neither
interrupts reasoning nor starts a second prompt.

| Trial | DMs sent | First send | First tool offer | Separate inbox dispatches (first) | Final integration |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4 | 4 | 21.5 s | — | 4 (223.8 s) | 160.7 s |
| 5 | 13 | 13.1 s | — | 13 (249.9 s) | 222.2 s |
| 6 | 12 | 10.4 s | 13.7 s | 4 (227.5 s) | 171.5 s |
| 7 | 10 | 8.0 s | 8.1 s | 0 | 142.5 s |
| 8 | 13 | 9.0 s | 9.1 s | 0 | 167.2 s |
| 9 | 6 | 43.6 s | 55.1 s | 0 | 216.3 s |

**Runtime changes.** Trials 1–5 used the code at `af0e192`. Trial 6 used an
intermediate build with tool-result delivery. After trial 6 we added confirmation
at verified wait checkpoints as well as successful turn completion. Trials 7–9
used that corrected build, with runtime files matching `01ecf04`.

**How to read the counts.** We matched `notice/offered`, `dispatch/dm` and
`delivered/dm` by event `request_id`. An offer means the tool result contained the
message. A confirmation can occur much later; neither proves attention. In
trial 6 the four inbox dispatches overlap the twelve offers. In trials 7–9 all
29 messages were offered and confirmed without separate inbox turns. Unconfirmed
messages remain eligible for redelivery. This is not an exactly-once guarantee.

## Stage 11.1 exit decision

**Met for this configuration.** Trial 9 satisfied the [single-start criterion](plan.md#exit-criterion):
the team formed itself, divided work, dealt with failing tests, verified the
combined revision and prepared a reviewable local PR without operator direction.
Trial 7 separately demonstrated Git conflict resolution. Trial 8 showed that
peers could test one another's edits before integrating a complete release.
Building directly on a peer's **unmerged** commit remains covered by
[deterministic checks](stage-11-1-autonomous-workspaces.md#deterministic-verification),
not by a live observation.

### Limits and next experiments

- **No speed or cost claim.** One observation per condition, one model and a
  small Python application cannot establish a recruitment threshold, a team
  advantage or a best starting size. Both trials 4 and 5 ended with two peers;
  neither was a forced-solo control. Inference consumption and cost are unknown.
- **No production rollout.** Commands ran offline, not the entire application.
  The trials did not exercise remote publication, CI or a real deployment.
  The private records support operator rechecks, not public reproduction of
  the exact tasks. Use the [runbook](live-testing.md) for a comparable fixture.
- **Investigate board searches.** Every run recorded at least one
  `search/INVALID_QUERY` followed by a successful search. The events show
  recovery, not why queries were rejected. Check the tool guidance and invalid
  input handling before attributing this to model behavior.
- **Compare like with like.** Repeat the fresh issue 4 conditions across models
  and multiple runs with fixed snapshots, limits, runner and checks. Record
  verification, interventions, recruitment and message-driven decisions alongside
  elapsed time and usage where available. Include a separate solo-only control
  if measuring the benefit of collaboration. Keep continuations separate.
