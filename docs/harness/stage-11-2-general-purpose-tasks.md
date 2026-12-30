# Stage 11.2 — General-purpose autonomous tasks

**Proposal · Evaluation before [Stage 12 packaging](plan.md#stage-12--package-install-and-operate-the-application).**
No trials in this proposal have run. This stage changes neither the runner nor
its permissions.

Can a user bring a question, a folder of evidence or an idea and leave with a
useful, verifiable deliverable, **without setting up a repository, managing a
team or maintaining a custom toolchain**?

[Stage 9](stage-9-task-workspaces.md#reproduce-the-exit-checks) demonstrated
report continuation with scripted decisions. The [nine Stage 11.1 trials](live-trial-results.md)
demonstrated autonomous engineering in one Python project. Neither tells us
whether a team can investigate an open question, challenge its assumptions and
turn evidence into a decision or an implementation plan.

## Scope and stopping rule

Run **five fresh tasks and one continuation**, once each, against the same
pinned build. Add one offline tool-availability check, not another
model trial. Stop there and report the results. If a required capability is
absent, record what it prevented. Do not install it for the team, rewrite the
task to make it pass or keep rerunning until a preferred behavior appears.

The deliverables are private trial records, a public summary and a short
list of evidenced limitations for the packaging decision. This is not a project
to build a browser, implement document converters, add a package service or
preinstall every language. A failed task is a valid finding, not an automatic
requirement to fix the harness before Stage 12.

## Trial conditions

- Start each run with **one peer**, no assigned roles or prescribed method.
  Retain the normal tool guidance. Let peers recruit, disagree, revise, write
  scripts or work alone. Non-code describes the requested outcome, not a ban on
  using code. Only trial 6 inherits task artifacts, not peers or approvals.
- Use an ordinary directory, not a Git checkout or GitHub issue. Keep the
  original inputs read-only. Use the task's versioned reports for delivery.
  Check what the user can actually open after the run, not just what the team
  says it produced. Record any special export steps or missing files.
- Pin the model, effort, app and runner. For comparison with Stage 11.1, propose
  `gpt-6.2-sol` at high effort, 900 seconds per run, three concurrent and five
  cumulative peers. Require explicit approval for live spend and data sharing
  before launch. Time limits are not a cost cap. Record unknown usage as unknown.
- Use shared drafts, isolated execution and no remote publication. Permit
  task-local edits for making deliverables. Keep peer lookup offline except
  where the table specifies public research. Use synthetic or public inputs;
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
| 4. Software engineering investigation | Compare ways to keep intermittently connected field devices in sync. Recommend an approach for the supplied workload, including when a different approach would be better. | Check primary technical sources, assumptions about failures and trade-offs. Challenge the recommendation with duplicate, delayed and conflicting updates. Separate measured results from estimates. No implementation required. |
| 5. Idea to blueprint | Turn an early product idea into a defensible design and implementation plan. See the brief below. | Check whether the design follows from the evidence, alternatives were seriously considered and another team could start work without inventing the missing decisions. |
| 6. Change of direction | Continue trial 5 with a changed requirement. Return the revised design and plan, and explain what changed. | Compare versions. Trace the change through assumptions, interfaces, delivery order, tests and risks. Verify unchanged evidence survived and superseded advice is no longer presented as current. |

Use a separate fixture for each fresh task. In particular, do not carry the
research from trial 4 into trial 5. Trials 1–2 use fixed local evidence.
Trials 3–5 permit peer-selected public HTTPS lookup; trial 6 may use the same
grant afresh. Record whether the team found sources itself, relied on supplied
documents or could not access suitable material. A remembered URL is not
evidence of retrieval. Check time-sensitive claims against dated material
captured during the run, not a later version of the page.
If trial 5 leaves no usable output, record trial 6 as blocked by its prerequisite
rather than providing an operator-written design.

### Idea to blueprint: a concrete brief

> We want small venues to keep admitting ticket holders during an internet
> outage. Venues have several entrances, ordinary phones and no on-site IT
> staff. We have two developers and eight weeks to pilot. What should we build
> first, and why? Give us a design we can review and a project plan we could
> hand to the implementation team. We are not asking for the application yet.

For the continuation:

> The pilot venue has confirmed that entrances cannot communicate with each
> other during outages. It will accept some duplicate admissions, but needs to
> reconcile them afterwards. Revise the proposal and plan for this constraint.

This tests the work **before** a coding ticket exists. Look for evidence that
the team researched the problem, generated materially different ideas, compared
costs and failure modes, and rejected or revised an option for a reason. Assess
those decisions in the artifacts and observable actions, not private reasoning.
Do not insist on a particular stack, number of ideas or brainstorming ritual.

A useful blueprint makes the boundaries, data flows, assumptions, unresolved
decisions and pilot success criteria clear. A useful plan identifies what to
validate first, dependencies between milestones and how to test completion.
Check that the proposed guarantees are possible during an outage and that the
plan fits the stated staffing and time. A polished document alone is not a pass.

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

### A bounded toolchain check

An engineering investigation might recommend Go for a new application. That
can be a sound recommendation even if the team cannot build it here. Do not
require Go in trial 5 or mark a design down because the runner lacks a compiler.

Separately, in the same pinned runner, check whether a small supplied Go program
can be built and run without operator preparation. Record tool discovery,
version if available, command result and the effective download policy. If Go
is missing and acquisition is unavailable, stop at **blocked: toolchain**.
Do not rebuild the image, switch languages or claim the program failed a test.
This check establishes runner capability, not autonomous language selection.

For any naturally encountered gap, record the desired tool, why it mattered,
whether a peer found a viable alternative, quality lost, repeated setup and
operator work required. Distinguish a missing executable from an inaccessible
source, file-format limit, expired deadline or unsupported export.

**Possible follow-up, not a Stage 11.2 deliverable:** evaluate an opt-in way for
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

**Stage exit:** account for every planned trial and the toolchain check in
`general-task-trial-results.md`, including blocked or inconclusive outcomes.
State separately whether the evidence demonstrates a useful non-code deliverable,
a research-backed engineering blueprint and autonomous collaboration outside
implementation. Do not claim any capability solely because the evaluation ended.

For Stage 12, list what works out of the box, what requires explicit grants or
operator preparation, and what is unsupported. Recommend a separate follow-up
only where the evidence justifies it. Do not turn the limitations list into a
packaging checklist or silently broaden default permissions.
