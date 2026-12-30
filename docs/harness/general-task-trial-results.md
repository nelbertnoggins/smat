# Stage 11.3 — General-purpose task results

**In progress: three of six assessed.** Solo peers completed the evidence
review and data investigation. A three-peer team produced a useful fleet
budget but missed restrictions on business use. All three runs required
operator retrieval. These cases do not measure general accuracy.
See the [trial protocol](stage-11-3-general-purpose-tasks.md) and
[offline controls and frozen inputs](stage-11-3-preflight.md).

| Trial | Outcome | Delivered work |
| --- | --- | --- |
| 1. Evidence review | Met, unassisted | Markdown buyer briefing v1 |
| 2. Data investigation | Met, unassisted | Corrected site CSV v1 and Markdown reconciliation v1 |
| 3. Public research | Partial, unassisted | Markdown fleet decision note v1 |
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

## 3. Public research

**Decision quality.** The team calculated the monthly costs correctly. It
compared a single network with a split route, excluded a consumer-only
membership and showed how an earlier start could change the bill. It did not
present a price from another area as a local quote. Its cheaper evening plan
was conditional on the operator accepting separate business logins and cards.

The note was useful for budgeting but not ready to give to drivers. The
operator's published terms distinguish discounted app sessions from fleet
accounts, which pay the standard rate even at night. The team's fallback was
to tap a company card at the cheaper of two networks. One network's published
terms restrict use to personal, non-commercial purposes. Checking the price
on the charger would not settle that question. The team also used a clearly
labelled example instead of that network's published 150 kW rate and an older
roaming FAQ instead of the current per-card fee. The evaluator found these
terms independently during the run. No future site price was guaranteed.

**Source evidence.** No URLs were supplied. The evaluator matched all 450
lookup requests with their outcomes. Of these, 128 returned text from 71
distinct URLs and 322 were rejected. The count includes repeated requests,
parts of pages and material unrelated to pricing. All 12 links in the note
opened for the evaluator, 11 during the run and one afterwards. The team
retrieved five directly and used operator records or excerpts for six others.
It listed the remaining homepage as accessed despite rejected requests, but
explicitly said it had not verified that network's price.

The three operators' pricing pages exceeded the 64 KiB lookup limit when the
evaluator fetched them. The team found smaller public JSON records for two
networks. It did not discover every relevant URL. The generic rejection does
not distinguish page size from other failures. Public lookup made research
possible, but did not reliably surface the terms governing the decision.

**Team and delivery.** The starter recruited two peers. One checked evening
pricing, membership eligibility and arithmetic. The other researched the
fallback and roaming fees. Their findings informed the starter's sole
publication. Three Python commands and one awk command succeeded on the input
snapshot. They checked calculations, not eligibility or the final note. Three
board queries were rejected. No waits, wakes, retirements, steering or tool
installation were observed. The operator copied v1 from the task home via
Docker and verified its bytes against the catalog and both CLI hashes.

## Run conditions

Trials 1–3 used SMAT `f4d7bb6`, `c6c9cc4` and `1289cd3` respectively
(documentation changes only). All used the [pinned images](stage-11-2-preflight.md#repeat-the-offline-capacity-check),
Copilot CLI 1.0.129 and `gpt-6.2-sol` at high effort. One starter, ceilings of
six concurrent and twelve cumulative peers, 1,800 seconds. App: 4 CPUs, 4 GiB,
512 PID/thread slots. Read-only directory, shared draft edits, isolated
offline jobs, no output writes to the input folder or remote publication.
Only trial 3 allowed public HTTPS document lookup.

| Trial | Seconds to stop | Peak active / admitted | Recruits requested / denied | Jobs exited 0 / ran | App peak MiB / slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 55.531 | 1 / 1 | 0 / 0 | 1 / 1 | 390.3 / 63 |
| 2 | 61.822 | 1 / 1 | 0 / 0 | 2 / 2 | 394.8 / 62 |
| 3 | 361.419 | 3 / 3 | 2 / 0 | 4 / 4 | 787.9 / 169 |

App peaks include startup and access checks. No failed launches, app CPU
throttling, OOM events or PID denials were recorded. Live database and job
peaks, provider throttling, usage and cost are unknown. Live continuation
has not yet been tested in this stage.
