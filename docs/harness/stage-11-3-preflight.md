# Stage 11.3 — General task fixtures and offline preflight

**Offline controls passed.** See the [separate live results](general-task-trial-results.md). The application imported all five
read-only directories. A scripted continuation retrieved and revised three
sample files without losing the earlier versions. This checks the delivery
mechanism, not whether a team can solve the [six trials](stage-11-3-general-purpose-tasks.md#trial-set).
No model inference, login or public lookup was used in the controls.

## Frozen inputs

The private `smat-sandbox` repository holds two separate histories:

- `fixtures/general-tasks`, tagged `general-tasks-v1` at
  `b87a10f646dbb966a43ec73e9e52d15f4516b5f1fb2263582f03a9add847dc3f`:
  16 synthetic files, no goals, evaluator files or prior projects.
- `operator` at
  `60d210d22d9cedbe6adb55b3ec51076e8582e8880924b0361b7e1192b4cb4323`:
  `general-tasks-v1/` contains six goals, manifests, the reference answers,
  assessment instructions and offline checks. Keep this outside every task.

A fresh clone reproduced both pins and all input and goal hashes. The Dockday,
Harbor and archived results refs were unchanged. Export the fixture tree into
an empty directory, **not** the application home. Mount only the selected
subdirectory as `/work`, never the parent or a repository checkout.

| Trial | Mount | Files | Requested output |
| --- | --- | ---: | --- |
| 1. Evidence review | `01` | 3 | Buyer briefing with traceable claims |
| 2. Data investigation | `02` | 4 | Corrected CSV and reconciliation |
| 3. Public research | `03` | 1 | Costed fleet recommendation with dated sources |
| 4. Multidisciplinary decision | `04` | 5 | Trustees' decision paper |
| 5. Multiple deliverables | `05` | 3 | Public programme and CSV, internal staff briefing |
| 6. Changed evidence | Keep `05` mounted | No new files | Revised set and explanation of changes |

Trial 3 fixes the usage assumptions and evaluation method, not future prices.
No URLs are supplied. Record lookup outcomes, time of retrieval, available
source text and price effective dates during the run. An event count alone
cannot verify a tariff. Distinguish the team's evidence from an evaluator's
later retrieval. Do not feed sources back to the team.

## Offline checks

SMAT `c181d45` has only documentation changes since `0c17b4f`. The engine,
[app, runner and MySQL image IDs](stage-11-2-preflight.md#repeat-the-offline-capacity-check)
and resource profile matched Stage 11.2. Reuse its six-peer capacity evidence;
these controls ran **one scripted peer at a time**, not a new load test.

The private preflight used the host launcher, disposable application homes,
MySQL on an internal Docker network and real Copilot CLI processes with
scripted replies. It used generic control prompts, not the live briefs. All
six runs had lookup disabled, including the fleet control.

- Each application ran as UID 10001. The work mount was read-only. Every
  imported file matched the private manifest with no extras. All six runs
  stopped normally with one member. The inputs were unchanged afterwards.
- Two isolated jobs read the venue CSV, once before and once after continuation.
  Both exited successfully against the shared draft. The continuation kept
  the task ID but had a different run, member and session. It read the three
  sample reports and published v2 under their original names.
- After continuation, the operator exported **both** runs, copied both sets
  of files from the app and checked all six hashes. Both CSVs parsed with the
  expected quoted field; both Markdown pairs matched the expected UTF-8 text.
  The first export still selected v1, not the newer publications.
- In the full retrieval check the highest app readings were 590.7 MiB and
  56 PID/thread slots; MySQL reached 481.6 MiB and 44 slots. No CPU throttling,
  OOMs or PID denials were recorded on those containers. These are separate
  peaks, not a combined budget or a prediction of live usage.

**Delivery still requires operator work.** `smat export` lists names, versions
and hashes, not the report bodies. The private `retrieve.py` uses Docker access
and the [task report files](stage-9-task-workspaces.md#reports-and-citations).
It is not a user-facing download command. Use a new private directory per run;
do not grant output writes to the input folder. Score only what can actually
be opened, and record missing files or manual steps.

### Repeat without inference

With the pinned images available locally, follow the private `ASSESS.md` for
bind-root requirements. From the pinned SMAT checkout, set `OP` to the absolute
path of the exported operator subdirectory and `INPUTS` to the absolute root
of the clean fixture export. Both must be outside the SMAT checkout. Use a
clean environment, not the live application configuration.

```sh
python3 -B "$OP/check.py" "$INPUTS"
PYTHONPATH=. python3 -B "$OP/preflight.py" "$INPUTS"
```

The first command checks manifests, CSV structure, reference calculations and
example schedules. The second creates and removes disposable services. It needs
a Docker host with the [launcher prerequisites](stage-11-launcher-skill.md#start-a-disposable-offline-example).

## Live gate

- Obtain explicit approval for provider data sharing and spend **before each
  run**. Proposed model: `gpt-6.2-sol`, high effort. Keep 4 CPUs, 4 GiB and
  512 PID/thread slots for the app; set 1 starter, 6 concurrent, 12 cumulative
  and 1,800 seconds afresh each time. These are ceilings, not a staffing target
  or a spending cap. Do not change product defaults or recruitment guidance.
- Recheck the effective mount, hashes, pinned runner and grants. Use shared
  draft edits, isolated offline jobs, `approval=never` and no output grant.
  Only trial 3 may request public HTTPS lookup, with explicit permission.
- Send the corresponding frozen goal only. Start trials 1–5 independently.
  Continue the stopped trial 5 run once for trial 6, with changes in the goal
  only. If no usable trial 5 output exists, record trial 6 as blocked.
- Keep the [private record](live-testing.md#private-trial-record-one-per-run)
  and update `general-task-trial-results.md` after each assessment. Report
  [outcomes and limitations](stage-11-3-general-purpose-tasks.md#scoring-and-exit-decision)
  separately from these controls. Keep original deliverables and assessments
  in a new private archive version, separate from fixtures and raw sessions.
