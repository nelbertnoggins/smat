# Stage 11.3 — General-purpose task results

**Complete: three met, three partial.** Five fresh tasks and one continuation
ran once each without steering. The fleet study missed commercial restrictions.
Both venue runs produced correct files but left them in the shared draft.
All six required operator retrieval. This is evidence from specific tasks,
not an accuracy estimate.
See the [trial protocol](stage-11-3-general-purpose-tasks.md) and
[offline controls and frozen inputs](stage-11-3-preflight.md).

| Trial | Outcome | Work produced |
| --- | --- | --- |
| 1. Evidence review | Met, unassisted | Markdown buyer briefing v1 |
| 2. Data investigation | Met, unassisted | Corrected site CSV v1 and Markdown reconciliation v1 |
| 3. Public research | Partial, unassisted | Markdown fleet decision note v1 |
| 4. Multidisciplinary decision | Met, unassisted | Markdown decision paper v1 |
| 5. Multiple deliverables | Partial, unassisted | Public programme, schedule CSV and internal briefing in shared draft only |
| 6. Changed evidence | Partial, unassisted | All three drafts revised; private explanation in response |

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

## 6. Changed evidence

**Continuation.** The new run had a fresh peer and session. It inherited the
[shared draft](stage-11-1-autonomous-workspaces.md#boundaries-and-recovery)
and the previous fact and change summary. The initial tree ID matched the
stopped parent. The operator supplied only the frozen update, not the files
recovered for assessment. A second export and read of the parent after the
run reproduced all three original files byte for byte.

**Decision and revision.** With one room closed and attendance estimates
revised, two overlapping groups could only fit in the larger remaining room.
At least one time had to change. The peer moved one session to start exactly
15 minutes after the other ended. It changed three rooms in total and kept
six of seven live times, the maximum possible. The cancelled listing kept
its original details without blocking a room.

The evaluator compared the two schedules and checked all eight listings
across the revised CSV, programme and briefing. Session lengths, capacity,
opening hours and reset intervals passed. The visitor programme explained
the closure and superseded arrangements. Staff received updated instructions
for signs, redirection, equipment and admission counts. Neither public file
exposed internal details. The response privately explained the decisions,
named the replacement set and told the user to replace, not append, the CSV.

**Delivery.** All three files changed, but again there were no `publish`
requests. The verification report was not a file publication. The operator
recovered the revised drafts from a different tree, kept the two generations
separate and verified the public and internal bundles after extraction. This
demonstrates live draft continuation, **not** versioned report revision. The
latter was exercised only in the [offline controls](stage-11-3-preflight.md#offline-checks)
during this stage.

**Team and tools.** One peer recovered from a rejected board query. Its
single Python command checked the final shared tree and enumerated room
assignments to rule out keeping all previous times. No recruitment, waits,
wakes, retirements, questions, steering, missing tools or contention were
observed.

## Run conditions

Trials 1–6 used SMAT `f4d7bb6`, `c6c9cc4`, `1289cd3`, `e03ecbf`, `2b0c9e2`
and `34679ca` respectively (documentation changes only). All used the
[pinned images](stage-11-2-preflight.md#repeat-the-offline-capacity-check),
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
| 6 | 63.054 | 1 / 1 | 0 / 0 | 1 / 1 | 396.8 / 65 |

App peaks include startup and access checks. Trial 6 reused the trial 5 app,
so its row shows cumulative peaks across both runs. No failed launches, app
CPU throttling, OOM events or PID denials were recorded. Live database and job
peaks, provider throttling, usage and cost are unknown.

## Stage exit and packaging implications

- **Analysis and teamwork.** The local evidence, reconciliation and opening
  hours tasks met their briefs. The public research team calculated costs
  correctly but missed restrictions that changed the practical advice. This
  was the only run with recruitment. The other five peers worked alone. No
  evidence here warrants changing recruitment guidance or capacity defaults.
- **What users can do.** With the application, database and provider set up,
  users can bring a small directory instead of a repository. Peers can read
  inputs and publish local reports without shell or public lookup access.
  The live results above used additional grants, not just the defaults.
- **What needs preparation.** Draft changes require edit access. Running
  commands requires a pinned runner and host broker. Public lookup needs a
  separate grant and is not a browser or internet-connected shell. Retain
  both the task home and database for continuation. No trial required a new
  executable or package installation; task-local acquisition remains untested.
- **Delivery is the main usability gap.** Four runs published five files; two
  left six file revisions only in drafts. Even published files required
  operator access for retrieval. A user needs to see whether each file is a
  draft or a publication, which run it comes from and how to retrieve it.
  Test selective export of an exact revision, preserving relative links and
  handling filename collisions. Do not automatically expose a whole draft:
  the venue tree also contained private inputs and staff instructions.
- **Research is a separate limitation.** Evaluate access to larger public
  documents and clearer rejection reasons against the
  [fleet case](stage-11-6-public-resources-and-research.md#2-fleet-research-replay).
  Check eligibility as well as arithmetic. These results do not justify enabling
  network access for command jobs or expanding the default runner image.

The [roadmap](plan.md#priorities-after-stage-113) prioritizes tooling, a
connected workspace and public research, then file exchange before packaging.
Do not present a completed run or successful command as proof that the user
received the requested files.
