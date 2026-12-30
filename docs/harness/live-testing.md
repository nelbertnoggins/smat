# Live test: one issue, one starting peer

Test whether a team can deliver a verified change without a prescribed workflow.
This is the [Stage 11.1 trial](plan.md#exit-criterion), not a benchmark score or
an exact reproduction of the paper. **Only the live launch below uses paid
inference.** The result stays local, including the proposed PR.

See the [nine Stage 11.1 trial results](live-trial-results.md) for observed
team decisions, message timing and the limits of the evidence.

## Prepare once

1. Use a private fixture repository with a tagged baseline, one known failing
   test and issues that state outcomes. Keep the scoring notes **outside the
   default branch**. Start with a small repair, then try a change with overlapping
   requirements. Each issue should stand alone on the same baseline.
2. Follow the [launcher setup](stage-11-launcher-skill.md) with a dedicated home,
   private MySQL and an **empty non-Git** `SMAT_WORK` mounted read-only. Use a
   dedicated network with outbound access for GitHub and Copilot, not the
   `--internal` example. Run `smat up`. Build the [isolated runner](stage-11-1-autonomous-workspaces.md#configure-a-task)
   from trusted SMAT code and keep `smat runner` running in a second terminal.
3. In a private interactive terminal, use `smat login github` for the app's
   GitHub account (read access to the fixture and its issues is enough). Use
   `smat login copilot` separately before live work. Logins may persist in
   plaintext in the dedicated home. The host's `GH_TOKEN` is not forwarded.
   An environment token overrides stored `gh` credentials and cannot be
   auto-refreshed by `gh`. Automatic refresh depends on the installed CLI and
   the type of stored login. SMAT already uses the app's `gh` credential helper
   for HTTPS Git transfers. No host Git configuration change is required.

For this dedicated test home, set `$SMAT_HOME/config.toml` as follows. Replace
`MODEL_ID` with the exact approved, enabled ID. These defaults affect **other
launches in the same home**. Use `--access review` to override edit access.

```toml
provider = "copilot-login"
model = "MODEL_ID"
# effort = "high"  # optional; use a level the selected model supports
access = "edit"
layout = "shared"
execution = "isolated"
network = "offline"
approval = "never"
seconds = 900
initial = 1
concurrent = 3
cumulative = 5
```

`offline` disables peer-selected lookups. Shells have no network. The selected
issue and repository are still fetched by the app and the model provider can
receive their contents. `never` disables remote publication proposals, not
local review. The deadline and peer limits **do not cap spend**.

## Preflight without inference

Set the fixture and issue number on the host. Use the canonical GitHub name.
This contacts GitHub and checks the broker connection. The scripted provider
only exercises the board, not the repository tests or the live model.

```sh
repo=OWNER/REPO
issue=1
url="https://github.com/$repo/issues/$issue"
smat start --provider scripted --access review --approval never \
  --execution isolated --network offline --github "$url" 'Check the fixture import.'
```

Use the returned **run ID**, not the task ID:

```sh
smat follow PREFLIGHT_RUN_ID
smat review PREFLIGHT_RUN_ID
```

Require a normal stop, the expected `snapshot.url`, issue text, comments and
`snapshot.revision`, an empty `diff` and no `proposals`. GitHub issue imports
use the **current default branch**, not a tag. Compare the revision to the
baseline SHA before spending and check again in the live result. If either
code or issue content changes, treat it as a different trial. Do not reset a
shared branch or merge trial patches into the baseline.

## Live launch — explicit opt-in only

Confirm permission to send the inputs to the provider, model pricing, spend
allowance, deadline and peer limits first. Each recruited peer may incur
charges. If you require a hard cap, arrange it with the provider before launch.
Use the same `issue` and `url` as above. Start a new task, not a continuation.

```sh
smat start --github "$url" "Implement issue #$issue, verify the changes and prepare a pull request."
```

Record the run ID and effective settings, including `effort` from the launch
response (`null` means no explicit request). Do not suggest roles, tests,
recruitment or a branching strategy. Observe with `smat follow RUN_ID` or
`smat summary RUN_ID`. Ctrl-C only detaches. `smat stop RUN_ID` ends work.
If submission disconnects, check `smat list` before retrying. Log any operator
answer, steering, recovery or stop with its time and reason. Count a directed
repair as assisted, even if it succeeds.

## Inspect the stopped run

Save evidence on the host outside all repositories and task mounts. It can
contain private source, messages and model output. Replace `RUN_ID` below.

```sh
run=RUN_ID
umask 077
out=$(mktemp -d)
smat summary "$run" > "$out/summary.json"
smat review "$run" > "$out/review.json"
smat export "$run" > "$out/export.json"
printf 'Private evidence: %s\n' "$out"
```

- **Outcome:** inspect `snapshot`, `integrated`, `diff`, `checks.diff_check`,
  `proposed_pr` and the team's reports. Check every acceptance criterion and
  look for skipped or weakened tests. A generic generated title and body do
  not establish that a peer prepared a meaningful PR. `proposals` should be
  empty, with no published URLs or pending publication in the summary.
- **Verification:** inspect `checks.commands` for initial failure and final
  checks. Require a relevant `finished` command with `matches_integration: true`
  and `exit_code: 0`. Record its `tree_id` and compare with `checks.tested_tree`.
  A matching tree identifies **starting content** only. Inspect the command,
  test selection and reported results; a successful `ls`, an earlier green
  draft or `turn_complete` is not verification. Mark missing evidence unknown.
- **Self-management:** use events, messages, drafts, branches and receipts to
  explain who chose the work and how it was integrated. A solo fix can pass
  the issue. It does not demonstrate collaboration. If overlap or conflict
  resolution didn't happen, record **not observed** rather than forcing it.
  Keep the full stage criterion open until the required behaviour is observed.

### Follow-up experiments

- **Communication:** repeat the same issue with `--initial 2` and no role
  assignments. In `export.json`, compare `notice/offered`, `dispatch/dm` and
  `delivered/dm` by event `request_id`. Check for replies or coordinated
  decisions **before** integration. An offer alone doesn't show influence;
  [acknowledgements can be delayed](stage-8-process-supervision.md#mid-turn-messages).
- **Integration:** in a dedicated fixture only, continue a completed issue
  against an independently advanced base that changes the same lines. Verify
  the conflict with `git merge-tree` beforehand. Use an authorized
  [base refresh](stage-11-1-autonomous-workspaces.md#configure-a-task) or
  record the use of a local upstream fixture. Specify behavior to preserve,
  not how to merge. Check `integrate/MERGE_CONFLICT` followed by successful
  integration, ancestry of both tips and fresh tests for both behaviors.
- **Dependencies:** include work that consumes the changed interface. Verify
  `base_on/ok` against Git parents. Distinguish a branch based on the latest
  integration from one based on another peer's **unmerged** commit. Neither
  intent in a message nor a clean merge alone proves stacked development.
  For a separate test, require one complete release of a new API and its
  consumers without prescribing a branching strategy. If peers choose a
  shared draft, check both authors' edits, stale-version retries, the tested
  draft tree and the number of updates to integration. A shared draft is a
  valid alternative, not evidence of stacking.

### Private trial record (one per run)

```text
UTC / run ID / issue URL / snapshot SHA and issue version:
SMAT revision / app and runner image IDs / provider, model and effort:
Goal / effective grants / deadline / initial, concurrent and cumulative limits:
Elapsed / peer count and peak / usage and cost (or unknown):
Initial failure / commands / final commit and tested tree / exit codes:
Acceptance checks / proposed PR / outstanding limitations:
Recruitment, coordination, overlapping work and integration evidence:
Interventions (time, reason, action; or none):
Verdict: issue passed/failed/inconclusive; assisted/unassisted; stage evidence:
```

Repeat with a fresh `start` and identical inputs, varying only the intended
setting. For a solo control, set `--concurrent 1 --cumulative 1` with one
initial peer. Record failures and timeouts too. Do not infer costs from elapsed
time or treat missing usage data as zero.
