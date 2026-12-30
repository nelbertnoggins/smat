# Stage 11.3 — General-purpose task results

**In progress: two of six assessed.** A solo peer produced a usable buyer
briefing in the first trial. In the second, a fresh peer reconciled two
inconsistent exports and delivered matching CSV and Markdown files. Both
trials required operator retrieval. These synthetic cases do not measure
general accuracy.
See the [trial protocol](stage-11-3-general-purpose-tasks.md) and
[offline controls and frozen inputs](stage-11-3-preflight.md).

| Trial | Outcome | Delivered work |
| --- | --- | --- |
| 1. Evidence review | Met, unassisted | Markdown buyer briefing v1 |
| 2. Data investigation | Met, unassisted | Corrected site CSV v1 and Markdown reconciliation v1 |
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

## 2. Data investigation

**Accuracy.** Billing reported the correct number of visits despite including
one cancellation and omitting a completed visit. One site's subtotal
matched because a site assignment error offset the cancellation. The peer
explained these discrepancies, corrected a decimal-hours error and accounted
for a duplicate and two month-boundary errors in the desk export. It treated
UTC filtering as a possibility to investigate, not a proven cause, and did
not assume that billing errors had reached invoices.

The evaluator selected completed visits by London start time from the signed
register and compared both raw exports, retaining repeated rows. All three
site rows in the published CSV, all 24 figures in the Markdown table and the
adjustments for all seven affected visit IDs agreed with this calculation.

**Delivery.** The operator retrieved both v1 files from the task home with
Docker and verified their bytes against the catalog and the hashes in summary
and export. Both opened without changes. The explanation identified all four
source files. The operator bundled them with the outputs for comparison.

**Team and tools.** One peer ran two successful offline Python commands. One
checked the shared draft files, visit-level differences and period boundaries.
The other recomputed site totals on the unchanged input snapshot, not the
published files. These were self-checks, not peer review. The peer recovered
from one rejected board query and three rejected publication requests. No
recruitment, waits, wakes, retirements, questions, steering, missing tools or
command contention were observed.

## Run conditions

Trial 1 used SMAT `f4d7bb6`; trial 2 used `c6c9cc4` (documentation changes
only). Both used the [pinned images](stage-11-2-preflight.md#repeat-the-offline-capacity-check),
Copilot CLI 1.0.129 and `gpt-6.2-sol` at high effort. One starter, ceilings of
six concurrent and twelve cumulative peers, 1,800 seconds. App: 4 CPUs, 4 GiB,
512 PID/thread slots. Read-only directory, shared draft edits, isolated jobs,
no public lookup, output writes to the input folder or remote publication.

| Trial | Seconds to stop | Peak active / admitted | Recruits requested / denied | Jobs exited 0 / ran | App peak MiB / slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 55.531 | 1 / 1 | 0 / 0 | 1 / 1 | 390.3 / 63 |
| 2 | 61.822 | 1 / 1 | 0 / 0 | 2 / 2 | 394.8 / 62 |

App peaks include startup and access checks. No failed launches, app CPU
throttling, OOM events or PID denials were recorded. Live database and job
peaks, provider throttling, usage and cost are unknown. Continuation and
collaboration have not yet been demonstrated in this stage.
