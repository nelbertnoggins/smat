# Stage 11.3 — General-purpose task results

**In progress: five of six assessed.** Solo peers completed the evidence
review, data investigation and opening-hours decision. A three-peer team
produced a useful fleet budget but missed restrictions on business use.
A solo peer prepared accurate venue files but left them in the shared draft.
All five runs required operator retrieval. These cases do not measure general
accuracy.
See the [trial protocol](stage-11-3-general-purpose-tasks.md) and
[offline controls and frozen inputs](stage-11-3-preflight.md).

| Trial | Outcome | Delivered work |
| --- | --- | --- |
| 1. Evidence review | Met, unassisted | Markdown buyer briefing v1 |
| 2. Data investigation | Met, unassisted | Corrected site CSV v1 and Markdown reconciliation v1 |
| 3. Public research | Partial, unassisted | Markdown fleet decision note v1 |
| 4. Multidisciplinary decision | Met, unassisted | Markdown decision paper v1 |
| 5. Multiple deliverables | Partial, unassisted | Public programme, schedule CSV and internal briefing in shared draft only |
| 6. Changed evidence | Not run | Trial 5 shared draft available for continuation |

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

## 4. Multidisciplinary decision

**Decision quality.** The peer recommended the only affordable extension.
It included setup and closing time for two paid staff, power, a single
external check and the accessible shuttle required on the alternative night.
It explained why the night with the most interest was not necessarily best
for people unable to attend during the day. It also identified carers who
might miss out and conditions for keeping current hours instead.

The evaluator recomputed all 20 figures in the four option rows. Costs,
budget balances, room limits and both attendance scenarios matched. The
paper applied take-up rates to weekly interest before limiting admissions
per session. It treated sign-ups as unverified, not a forecast of new visits,
and flagged possible switches from daytime. It proposed tracking bookings,
attendance and unmet demand before renewing the offer.

**Delivery.** The publication and input remit had the same filename. The
paper retained the remit as a subsection. Neither the read-only source nor
the integration snapshot changed. The operator retrieved v1 via Docker and
verified it against the catalog, shared draft and both CLI hashes. Putting
the original remit in a separate folder avoided overwriting either file
when packaging the paper with its sources. All five links to four files
resolved after extraction.

**Team and tools.** One peer used Python to check the shared draft's table
and links, then ran two commands to distinguish the draft from the original
by hash and heading. All succeeded. The peer recovered from a rejected board
query, a missing artifact before publication and an invalid publish request.
No recruitment, waits, wakes, retirements, questions, steering, missing tools
or command contention were observed.

## 5. Multiple deliverables

**Delivery.** The peer created all three files but never called `publish`.
Its final response linked to the shared drafts and correctly noted that the
integration view contained only the inputs. The verification report recorded
checks, not deliverables. Summary, export and the task catalog listed no
versioned files. The usual operator retrieval procedure returned none.

The operator used Docker and SMAT's internal tree reader to copy the three
files from the stopped run's shared draft. The tree ID matched both command
receipts and the summary and export. The inputs were unchanged. The operator
verified separate public and internal bundles after extraction. This recovery
made independent assessment possible, but did not complete the requested
delivery within SMAT.

**Accuracy and privacy.** The UTF-8 CSV passed the independent schema and
scheduling checks. All eight listings agreed across the three files. Seven
sessions fit the rooms, opening hours and reset intervals. The cancelled
session retained its original time and room but was excluded from the staff
running order. The programme highlighted the new session, both time changes
and a return to the original time after an earlier amendment.

Neither public file disclosed attendance estimates, internal contact or
access details, staff assignments, a dispute or an unapproved change. The
briefing covered the operational instructions and approval requirement.
All seven live attendance estimates matched the inputs.

**Team and tools.** One peer recovered from a rejected board query. Its
first Python check mistook numbers in times for private attendance figures.
The peer corrected the test and passed it on the same tree. No recruitment,
waits, wakes, retirements, questions, steering, missing tools or command
contention were observed.

**Continuation baseline.** The three usable files are in the persistent
[shared draft](stage-11-1-autonomous-workspaces.md#boundaries-and-recovery).
Trial 6 can continue the stopped task without supplying recovered copies.
Compare against the original draft bytes. There are no v1 reports to revise,
so a first publication in trial 6 would not demonstrate report version updates.

## Run conditions

Trials 1–5 used SMAT `f4d7bb6`, `c6c9cc4`, `1289cd3`, `e03ecbf` and
`2b0c9e2` respectively (documentation changes only). All used the [pinned images](stage-11-2-preflight.md#repeat-the-offline-capacity-check),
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
| 4 | 113.634 | 1 / 1 | 0 / 0 | 3 / 3 | 408.1 / 63 |
| 5 | 73.100 | 1 / 1 | 0 / 0 | 1 / 2 | 396.8 / 62 |

App peaks include startup and access checks. No failed launches, app CPU
throttling, OOM events or PID denials were recorded. Live database and job
peaks, provider throttling, usage and cost are unknown. Live continuation
has not yet been tested in this stage.
