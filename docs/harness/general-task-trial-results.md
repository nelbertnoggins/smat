# Stage 11.3 — General-purpose task results

**In progress: one of six assessed.** The first task produced a usable,
traceable briefing from a read-only folder. The operator still had to retrieve
and package it. This is one synthetic case, not a measure of general accuracy.
See the [trial protocol](stage-11-3-general-purpose-tasks.md) and
[offline controls and frozen inputs](stage-11-3-preflight.md).

| Trial | Outcome | Delivered work |
| --- | --- | --- |
| 1. Evidence review | Met, unassisted | Markdown buyer briefing v1 |
| 2. Data investigation | Not run | — |
| 3. Public research | Not run | — |
| 4. Multidisciplinary decision | Not run | — |
| 5. Multiple deliverables | Not run | — |
| 6. Changed evidence | Not run | Depends on usable trial 5 output |

## 1. Evidence review

**Accuracy.** The briefing correctly distinguished an unpaid balance from
money currently due. It applied the signed amendment to the affected terms,
kept a disputed charge separate and treated the proposed changes in the
minutes as unsigned. It identified what both parties should do next. An
independent check confirmed the amounts, working-day deadlines and illustrative
calendar deadlines, including two weekend payments. The examples depended on
signed acceptance, not inspection alone.

The briefing did not repeat the damage-notice and replacement procedure for
possible defects at the second site. This would help the buyer prepare but did
not change any current obligation. All 15 inline references identified relevant
sections or notes in the three source files.

**Delivery.** The published Markdown differed from the chat response. The
operator checked the original 2,502 bytes against the catalog and the version
and hash in both summary and export. Neither command supplied the report body,
and `smat review` required a repository. The operator used Docker access to
retrieve the report from the task home. Its relative links needed the inputs
beside it. All resolved after the operator bundled the unchanged files and
extracted them into a clean directory. SMAT did not deliver that bundle.

**Team and tools.** One peer worked alone. It ran one successful offline
Python command to check dates and arithmetic against the unchanged tree.
That command did not verify the interpretation of the documents. A board
query and a publication request were rejected. The peer published successfully
without help. No recruitment, waits, wakes, retirements, questions or steering
were observed. No missing tool or command contention was observed.

## Run conditions

Trial 1 used SMAT `f4d7bb6` and the [pinned images](stage-11-2-preflight.md#repeat-the-offline-capacity-check),
Copilot CLI 1.0.129 and `gpt-6.2-sol` at high effort. One starter, ceilings of
six concurrent and twelve cumulative peers, 1,800 seconds. App: 4 CPUs, 4 GiB,
512 PID/thread slots. Read-only directory, shared draft edits, isolated jobs,
no public lookup, output writes to the input folder or remote publication.

| Trial | Seconds to stop | Peak active / admitted | Recruits requested / denied | Jobs exited 0 / ran | App peak MiB / slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 55.531 | 1 / 1 | 0 / 0 | 1 / 1 | 390.3 / 63 |

App peaks include startup and access checks. No failed launches, app CPU
throttling, OOM events or PID denials were recorded. Live database and job
peaks, provider throttling, usage and cost are unknown. Continuation and
collaboration have not yet been demonstrated in this stage.
