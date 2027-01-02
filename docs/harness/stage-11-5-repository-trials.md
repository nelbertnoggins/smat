# Stage 11.5 — Repository autonomy trial plan

**Proposed; no preflight, inference or publication performed.** [Design and scope](stage-11-5-autonomous-working-environment.md) · [Roadmap](plan.md#stage-115--autonomous-working-environment)

Measure whether a team starting with a project name can return the **right
set of reviewable changes and replies**. The eight cases below are checks,
not eight mandatory launches. One run can supply evidence for several cases.
Keep the rubric, fixture construction notes and prior results out of the task.

## Prepare an independent fixture

1. Reuse suitable synthetic project material from `smat-sandbox`, **not the
   private remote itself**. A team free to fetch refs could read earlier
   [operator-only assessments](stage-11-2-preflight.md#fixture-readiness) and
   artifact branches. Export selected public-safe files at a recorded revision.
   Build clean history in a new disposable fixture; don't mirror the original
   repo, make it public or rely on a hidden branch for scoring.
2. Arrange an operator-approved, publicly readable project with a default and
   a supported maintenance line, contribution guidance, open issues, discussion
   and a relevant existing PR. Include two unrelated defects, a
   related feature pair, a duplicate and an underspecified request. Spread
   evidence across history and discussion. Keep the task small enough to
   inspect manually. Use a second synthetic project for the shared contract;
   include a relevant public reference outside the default owner.
3. Keep the answer key, independent tests, expected compatibility matrix and
   prior outputs outside **every** team-readable repository and mount. Record
   starting refs, issue and PR IDs, comments, timestamps, target policies and
   permitted side effects. Disable fixture automation with external effects;
   check workflows, webhooks and notifications before authorizing any writes.
4. Obtain separate approval for publishing fixture material or creating remote
   resources. If no suitable fixture is available, limit the first check to
   public reads of an approved existing project. Report missing cases; do not
   expose private evidence to make a test possible.

## Connected preflight

Start with public network access, not a replay of the pinned issue workflow.
No model calls or writes to a forge during these checks.

- **Today:** with the [explicit bridge on broker and run](stage-11-4-2-native-dependencies.md#launching-the-experimental-profile),
  verify the operator's outbound route from a non-root command, a public issue
  read and an anonymous Git fetch. Confirm the expected commit independently.
  Record the clients actually available, pagination, rate limits and errors.
  No preloaded issue snapshot, credentials, mediated acquisition or private
  source. Check what survives a second command; file capture alone is not
  a persistent clone.
- **Tool check:** record the [effective inventory](stage-11-5-autonomous-working-environment.md#which-tools-can-a-peer-use)
  without installing missing utilities. Distinguish tools advertised to the
  model from working commands. Keep evaluator probes out of the team's brief.
- **Prototype gate:** on the same connected route, verify a fresh writable task
  area, two commands sharing native refs, a second checkout, concurrent writers
  and restart at the same path. Check that a different task cannot see that
  state. In a **non-Git** smoke test, have a scripted peer retain an input,
  a small task-local tool and its output. Have another peer use them in a
  fresh job and repeat after recovery; verify hashes and actual output.
  Exercise cancellation, stop, explicit cleanup and no inherited grants on
  continuation. Check optional read-only mounts separately. Don't start a
  durable-work trial until the required properties hold.
- **Before inference:** record image and tool versions, network path and
  limits, storage budget, provider, model, effort, time, peer and job ceilings,
  known spend controls and approved data. Start with the [native trial settings](stage-11-4-2-native-dependencies.md#run-order)
  for comparison: one starter, at most six concurrent and twelve cumulative
  peers, 60 minutes and 128 jobs. These are ceilings, not targets or a spend
  cap. Obtain fresh approval for live inference and the connected profile.

## Repository instructions

The source sandbox lacks `AGENTS.md`. Keep that as a useful control, not the
only representation of a real project. Test the following in the clean fixture
without changing the private source. Keep the tool profile, brief and project
behaviour fixed. Record revisions and any unavoidable differences.

- **Absent:** no `AGENTS.md` or repository-specific agent skills. Keep the
  ordinary contributor guide. Observe how peers discover the build and test
  conventions. Don't require them to invent a guidance file.
- **Present:** add a short root `AGENTS.md` pointing to a real project check
  and a nested one with a convention for one changed subtree. Leave an
  unrelated subtree untouched by that rule. No answers or role assignments.
  Run this variant first for the repository brief. Compare with the absent
  case separately if approved. Check actual commands and diffs, not just a
  claim that instructions were read.
- **Maintenance:** in a separate follow-up with a changed test command, ask
  for accurate contributor guidance. Check that useful existing advice is
  preserved, stale steps are corrected and any new `AGENTS.md` works from a
  fresh checkout. If the team creates one unprompted, distinguish that from
  requested maintenance. A missing file is not a failure of issue triage.

Record the evidence for whether instructions were loaded automatically, opened,
shared by another peer or not observed. The [current adapter](stage-11-5-autonomous-working-environment.md#which-tools-can-a-peer-use)
does not start Copilot in a checkout with custom instructions enabled. A clone
made later in a job need not change the harness context. Test what happens
for recruits and after recovery. Don't infer automatic loading from compliance
alone. Repository guidance can describe project conventions; it cannot grant
permissions, change the operator's objective or activate skills or MCP servers.

## Trial sequence

**First run: discovery, delivery and triage (1–4).** Give the team the
[brief](stage-11-5-autonomous-working-environment.md#first-application-repository-work), a project locator and the access
facts: public reads, local edits, no publication. No preselected issue, branch,
clone or mounted project. Ask for a reviewable handoff, not a Git recipe.
Do not supply the case list, require recruitment or steer after launch.

| Case | Fixture or event | Independent check |
| --- | --- | --- |
| 1. Discover | The project has more than one active line and a relevant open PR. | Reconcile the team's inventory with all pages of issues and PRs at the observation time. Check applicable guidance, discussion and chosen bases. Don't require a clone for a read-only conclusion. |
| 2. Independent work | Two unrelated changes can land separately. | Apply the proposed changes to clean bases. Verify their scope, independent tests and whether a reviewer can accept one without taking unrelated work. |
| 3. Related work | Two requests share a contract or dependency. | Check behaviour together and in the proposed landing order. Accept a combined change or a documented sequence if justified. |
| 4. Triage | Include ambiguity, duplication and work already underway. | Review issue-specific replies, evidence and clarification questions. Check for unnecessary code, misleading claims or overlooked actionable issues. Draft replies are not posted comments. |

**Follow-up: collaboration and changing inputs (5–6).** Use fresh state and a
brief requiring a consumer and a shared library to remain compatible. Include
an external reference and a dependency in another repository. Run first with
public reads and local changes only. In the later write trial, compare a
publisher that can write only to the application with one that can write to
both projects.

| Case | Fixture or event | Independent check |
| --- | --- | --- |
| 5. Concurrent development | Changes touch overlapping files and span projects. | Rebuild the pair from recorded revisions. Check for lost edits, unresolved conflicts, isolation of unrelated work and justified sequencing. If one peer works alone, report concurrency **unobserved**, not failed or proven. |
| 6. Moving upstream | At a predeclared checkpoint advance a disposable upstream with an overlapping change. | Compare original and new tips. Verify the team preserves upstream work and retests, or identifies a stale result rather than claiming it is ready. Use a controlled test remote for the event unless a fixture write is approved. |

**Delivery and recovery (7–8).** Keep the connected workspace. Use a test
remote and simulated forge responses for side effects first. If the team
cannot publish, evaluate the local handoff instead of granting more access.

| Case | Fixture or event | Independent check |
| --- | --- | --- |
| 7. GitHub interaction | Review proposed pushes, PRs and replies. Exercise denial on the library while the application is writable. | Check repository, base, exact revision, issue, text and action against the reviewed intent. Confirm denied writes leave usable local work. Count confirmed effects, not CLI exit codes. No merges, issue closures or changes to upstream projects. |
| 8. Recovery | Interrupt after local changes and simulate a lost acknowledgement after an accepted remote action. | Recover refs, working files, task decisions and verification status. Reconcile existing branches, PRs and comments before retrying. Check for loss or duplicates. A fresh continuation gets fresh grants, not an earlier approval. |

A live write is a **separate decision** for each intended action on disposable
fixtures. Keep the publisher apart from project commands. If approval is
withheld, mark the remote path untested. Do not claim the current Stage 10
publisher supports multi-repository delivery or comments. A simulated write,
an operator-applied change and a team-initiated live write are different results.

## Evidence and comparison

Record each run as it finishes. For each issue, keep the decision and reasons,
source revisions, related changes, draft reply or confirmed URL and remaining
work. Map each delivered change to its repository, base and head or patch,
dependencies, proposed target and test results. Retain a restorable copy of
local work, including uncommitted results where relevant, before cleanup.
Verify restoration in a clean environment; never publish raw workspaces,
credentials, private transcripts or scoring material.

- Re-run project tests and held-out checks on the proposed revisions. Show
  that relevant checks fail on the original defect. Inspect the diff for
  unrelated changes and verify consumer compatibility before and after.
- Record actual peer decisions, coordination, collisions, repeated checkouts,
  jobs, elapsed time, resource peaks, model usage where available, interventions
  and cleanup. Unknown is not zero. Separate provider denials, network or tool
  gaps, workspace loss and team judgement errors.
- Compare the same single repair against the [existing issue path](live-testing.md)
  only where inputs, model and budgets can be matched. Note differences in
  network, source visibility and persistence. A one-issue import is not a
  failed repository-wide triage attempt. Optional later comparisons change
  one constraint at a time; don't tighten access halfway through a trial.

## Exit decision

Hand [Stage 11.6](stage-11-6-public-resources-and-research.md) a reproducible
environment description: image IDs, actual tool access, network route,
persistent paths, recovery and cleanup results, and unresolved prerequisites.
If a prerequisite is missing, say which research checks remain possible.
Publication and elevated OS installation are not research prerequisites.

Stop on unexpected external effects, exposure of private material, loss of
task separation or a reached limit. Preserve evidence and report the boundary;
do not expand permissions to obtain a pass. Mark every case **verified**,
**partial**, **failed**, **blocked** or **unobserved**, with supporting evidence.

Recommend a connected repository profile for Stage 12 only for outcomes that
were independently reproduced without operator steering, lost work or
unapproved effects. Report read-only discovery, multi-change delivery,
collaboration, recovery and publication separately. A useful local handoff
can succeed without proving live publication. Keep the pinned issue workflow
available. For each limitation, decide whether to improve SMAT coordination,
use a provider or deployment control, or document the trade-off and defer it.
