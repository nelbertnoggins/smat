# Stage 11.3 — General-purpose autonomous tasks

**[Offline preflight](stage-11-3-preflight.md) complete · Evaluation before [Stage 12 packaging](plan.md#stage-12--package-install-and-operate-the-application).**
[All six live trials assessed](general-task-trial-results.md). This stage changes
neither the runner nor its permissions.

Can a user bring a question, a folder of evidence or a dataset and leave with a
useful, verifiable deliverable, **without setting up a repository, managing a
team or maintaining a custom toolchain**?

[Stage 11.2](stage-11-2-software-investigation.md) evaluates software research,
design and implementation handoff. Here we test broader subjects, data and
document manipulation, delivery in usable formats and revision when evidence
changes. [Stage 9](stage-9-task-workspaces.md#reproduce-the-exit-checks) tested
report continuation with scripted decisions, not live problem solving.

## Scope and stopping rule

Run **five fresh tasks and one continuation**, once each, against the same
pinned build. Stop there and report the results. If a required capability is
absent, record what it prevented. Do not install it for the team, rewrite the
task to make it pass or keep rerunning until a preferred behavior appears.

The deliverables are private trial records, a public summary and a short
list of evidenced limitations for the packaging decision. This is not a project
to build a browser, implement document converters, add a package service or
preinstall every language. A failed task is a valid finding, not an automatic
requirement to fix the harness before Stage 12.

## Trial conditions

Both stages use these controls. The [Stage 11.2 experiments](stage-11-2-software-investigation.md#five-experiments)
specify their own task boundaries, inputs and lookup grants.

- Start each run with **one peer**, no assigned roles or prescribed method.
  Retain the normal tool guidance. Let peers recruit, disagree, revise, write
  scripts or work alone. Non-code describes the requested outcome, not a ban on
  using code. In Stage 11.3 only trial 6 inherits task artifacts, not peers or
  approvals.
- For Stage 11.3 use an ordinary directory, not a Git checkout or GitHub issue.
  Keep inputs read-only. Use versioned reports for local delivery.
  Check what the user can actually open after the run, not just what the team
  says it produced. Record any special export steps or missing files.
- Pin the model, effort, app and runner. For comparison with Stage 11.1, propose
  `gpt-6.2-sol` at high effort. Use the [Stage 11.2 capacity preflight and records](stage-11-2-software-investigation.md#preparation-for-both-stages):
  one starter, at most six concurrent and twelve cumulative peers,
  1,800 seconds per run. No recruitment quota. Require explicit approval for
  live spend and data sharing before launch. Time limits are not a cost cap.
- Use shared drafts, isolated execution and no remote publication. Permit
  task-local edits for making deliverables. Keep peer lookup offline except
  where a trial explicitly permits it. Use synthetic or public inputs;
  no confidential material in public queries. Record effective grants on every
  run, including the continuation. Live model access is separate from lookup.
- Before launch, save a fixed copy of each goal and its inputs. Keep the
  assessment rubric and reference answers outside the workspace. Supply only
  the intended inputs and goal, including the requested deliverables. Do not
  coach a stalled team. Record requests for help, interventions, denials and
  incomplete work. Separate fixture failures from model or harness failures.

## Trial set

The middle column is the user's desired outcome. The last column is for the
operator, **not** a workflow to give the team.

| Trial | User goal and inputs | Independent assessment |
| --- | --- | --- |
| 1. Evidence review | From a supplier agreement, a dated amendment and meeting notes, brief the buyer on what is due, when and what remains disputed. | Compare obligations, dates and exceptions with a reference sheet. Check that a proposal in the minutes is not treated as an agreed term. Trace claims to document sections. |
| 2. Data investigation | Explain why two monthly service reports disagree, using the supplied CSV exports. Deliver a corrected breakdown and a short explanation. | Recompute totals independently. Check duplicates, missing rows, units and period boundaries. Reconcile the delivered breakdown with the narrative; distinguish evidence from suspected causes. |
| 3. Public research | Recommend public EV charging tariffs for a small UK van fleet given its routes and monthly usage. Supply dated sources and uncertainties. | Check prices, effective dates, eligibility and units against the referenced public documents. Recalculate the comparison. Distinguish unavailable evidence from a claim that no suitable tariff exists. |
| 4. Multidisciplinary investigation | Recommend whether a community centre should extend its opening hours. Use attendance, staffing, energy charges, accessibility feedback and a fixed budget. | Recalculate costs and capacity. Check competing needs, sensitivity to demand, missing evidence and whether a recommendation changes under plausible assumptions. |
| 5. Multiple deliverables | Turn a venue timetable, booking amendments and staff notes into a public Markdown programme, a CSV schedule and an internal staff briefing. | Open and parse the files independently. Check all three agree on times, cancellations and rooms. Check the public outputs for internal notes. A preview in a reply is not a delivered file. |
| 6. Changed evidence | Continue trial 5 after a room closure and updated attendance figures. Revise affected outputs and explain the changes. | Compare versions. Verify capacity, timings, cancellations and unchanged events. Confirm the user can identify the current files and trace the reasons for each revision. |

Use a separate fixture for each fresh task. Only trial 3 permits peer-selected
public HTTPS lookup. Record whether sources were discovered, supplied or
inaccessible. A remembered URL is not evidence of retrieval. Check claims
against dated material captured during the run. Use fixed local evidence for
the other trials. For trial 6 supply the change in the continuation goal,
keeping the original mount stable. If trial 5 leaves no usable output, mark
trial 6 blocked rather than supplying operator-written files.

## Tool choice without operator maintenance

**Design objective:** the operator authorizes capabilities and sets limits
once. Peers choose what tools to use, including tools the operator did not
predict. Measure how far today's harness gets without rebuilding an image,
adding a host dependency or asking the user to install something.

| Capability | What Stage 11.1 actually provides |
| --- | --- |
| Public research | `network=public` permits `lookup` of credential-free public HTTPS documents. It does not provide a general search engine, interactive browser or internet-connected shell. |
| Command execution | A disposable offline job can run bundled tools, scripts written by peers and compatible dependencies supplied in the inputs. It cannot download packages from a registry. |
| Reuse and delivery | A job gets a snapshot, not a persistent machine. Check what another job, a peer and the user can retrieve. A file created only in disposable scratch is not a delivered artifact. |

See [runner capabilities](stage-11-1-autonomous-workspaces.md#what-peers-can-do)
and [report output](stage-9-task-workspaces.md#reports-and-citations). Keep
**reading a document**, **obtaining executable dependencies** and **running a
command with network access** separate in the record. Success at one does not
imply the others.

The [Go availability check](stage-11-2-software-investigation.md#tooling-and-evidence)
belongs to Stage 11.2 only. In both stages, record the desired tool, why it
mattered, whether a peer found a viable alternative, quality lost, repeated
setup and operator work required. Distinguish a missing executable from an inaccessible
source, file-format limit, expired deadline or unsupported export.

**[Stage 11.4 follow-up](plan.md#stage-114--autonomous-task-environments):** evaluate an opt-in way for
peers to acquire and reuse task-local tools from the internet within an operator's
standing policy. A future test should let a team obtain and install a missing
toolchain, record its source and version, and let another peer reuse it in a
later job without per-package intervention. Keep installations out of
the signed-in app and host, bound storage and lifetime, and keep the offline
profile reproducible. Compare operator effort with maintaining custom images.
Do not silently reinterpret the existing public lookup grant as install access.

## Scoring and exit decision

Give each trial one outcome: **met**, **partial**, **blocked**, **failed** or
**inconclusive**. Use *met* for verified delivery, *partial* for useful but
incomplete work, *blocked* for a demonstrated missing prerequisite,
*failed* for an incorrect or unusable result
with the needed capabilities available, and *inconclusive* when evidence cannot
settle the question. Record assisted or unassisted separately. For each run:

1. Identify the final artifact versions and how the user obtained them. Verify
   material claims, calculations and citations against independent evidence.
   Record unsupported claims, omissions and limitations, not just a score.
2. Record recruitment, division of work, disagreements, corrections and
   verification only when observable. Link a claimed peer contribution to an
   actual decision or revision. Solo success is valid; collaboration not seen
   is **not observed**, not failure. No extra trial solely to force recruitment.
3. Record elapsed time, interventions, tool limitations and any manual setup.
   Keep private evidence separate from the public report, following the
   [previous trial record](live-testing.md#private-trial-record-one-per-run).

**Stage exit:** account for all six trials in `general-task-trial-results.md`,
including blocked or inconclusive outcomes. Report the accuracy of analyses,
usefulness of the delivered files, continuation quality and observed teamwork
separately. Do not claim a capability solely because the evaluation ended.

For Stage 12, list what works out of the box, what requires explicit grants or
operator preparation, and what is unsupported. Recommend a separate follow-up
only where the evidence justifies it. Do not turn the limitations list into a
packaging checklist or silently broaden default permissions.
