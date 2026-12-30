# Stage 5: operating and recovering a team

Use the [single-host setup](stage-1-single-worker.md). Finish older runs before upgrading,
then run `python -m smat migrate`. Stage 5 adds tables without changing earlier
migration files. The Stage 4 worker image loads the updated tool definitions
from the host. No new image, external server or paid provider is required.

## Run controls

Start the supervisor in the foreground and use the printed run ID in a second
shell with the same database settings. This example uses the real Copilot CLI
and the local scripted model. The scripted scenario finishes quickly; the
integration tests below exercise the interruption points deterministically.

```sh
python -m smat run --runtime copilot --provider scripted-wait --repo . \
  --goal 'Check wait and wake' --concurrent 2 --cumulative 2 --max-calls 10

# In another shell:
python -m smat status RUN_ID
python -m smat pause RUN_ID
python -m smat status RUN_ID   # wait for paused, not just pausing
python -m smat resume RUN_ID
python -m smat events RUN_ID
python -m smat stop RUN_ID
python -m smat export RUN_ID > result.json
```

- `pause` commits a run-wide fence immediately. It prevents new dispatch,
  launches, member tools and gateway admissions. It cannot undo work already
  admitted. The supervisor drains wait and retirement boundaries, cancels
  active turns, removes compute and preserves private volumes and queues.
  `paused` confirms quiescence, not task completion. Keep the supervisor running.
- `resume` reopens a **paused** run. Existing active peers keep their permits,
  identities, sessions and workspace. A new lease must load the original
  session before it may do work. The usual wake FIFO and admission rules apply.
  Absolute deadlines keep running. Due timers queue while paused.
- `stop` also works during pause. It closes claims, seals outstanding events,
  cancels unfinished waits and pending admissions, and retains uncertain
  provider charges. The supervisor archives active and waiting Copilot
  checkouts using the [private retirement archive layout](stage-3-board-retirement.md#cleanup-and-archives).
  Only confirmed cleanup reaches `stopped`. A failed checkpoint retains its
  private volume for inspection. Ordinary turn completion also archives work.
  `stop_reason` describes how execution ended, not whether the task succeeded.

`status` separates **admitted** (ever), **team** (live, including waits),
**permits** (reserved slots including launches and teardown) and **working**
(active with a dispatched turn), plus pending inbox depth. Member rows include
recruiter and admission operation IDs, epoch, last container and session IDs,
health, recovery retries and usage. `events` is the ordered timeline; `export`
also includes the goal, notes, answer when available and individual provider
attempts. Protect these files. No operator command is a member tool.

## Interrupted supervisor

`recover` is a foreground takeover, not `resume`. Use it only after the original
supervisor has died. Keep the **same host, database, repository HEAD, image ID,
provider, receipt directory and archive directory**. Never delete the original
volumes or dispatcher receipts first. Defaults are under `$HOME/.local/state/smat/`
(`receipts/` and `archives/`); set `SMAT_RECEIPTS_DIR` and `SMAT_ARCHIVES_DIR`
to dedicated private directories outside the repository if needed.

```sh
python -m smat recover RUN_ID --repo . --provider scripted-wait
```

Supply the actual original provider. `--provider openai` explicitly opts back
into **paid inference**. For cleanup only, issue `stop` before `recover`. A
stopping run only reconciles cleanup; a paused run stays paused until resumed.
Another live supervisor holding the MySQL run lock prevents takeover.

1. Fence abandoned leases and mark outstanding reservations uncertain. Remove
   all old writers for the run/member before launching a replacement. Docker
   stdio cannot be reattached safely, so the supervisor replaces compute, not
   the logical peer. Unready launches can be rebuilt from the original admission;
   completed admissions never generate a second operation or handoff.
2. Reconcile interrupted suspensions, wakes and retirements. Reload an active
   session with ACP `session/load` on its own volume. A wait restore additionally
   requires the matching wait receipt. Failed reloads retry with bounded backoff,
   never with a fresh session. Missing evidence can end in `CHECKPOINT_FAILED`.
3. Reclaim an interrupted inbox event with its original batch and sequence.
   The dispatcher checks the run/member-scoped Agensh completion receipt before
   prompting. A matching receipt skips inference; the receipt records completion,
   not private answer text. A recovered kickoff answer can therefore be null.
   Without a receipt, replay is **at least once** and carries an uncertainty
   warning. Model work and arbitrary side effects are not exactly once. A new
   tool request ID is a new attempt; same-ID mutations replay stored results.

There is no watchdog, cross-host failover, automatic artifact expiry or disk
quota. `recover` needs the original local state. Preserve evidence if cleanup
fails, fix the underlying issue and retry. The fake runtime uses database
snapshots for active history and has no native journal or host ACP receipts.

## Usage and budget

`--max-calls` still limits attempts. `--max-tokens` and `--max-microusd` are
positive integer run-wide ceilings (one million micro-USD = USD 1). They cover
**settled plus outstanding** usage across all peers, including retirees. The
controller reserves both under the same run lock before each provider request.
A denied request does not contact the provider or consume a call. It fences the
run with `budget_limit` or `model_limit`.

The text-only OpenAI adapter models standard GPT-4.1 at 2 micro-USD per input
token and 8 per output token, without cache discounts. Rates are recorded per
run. Verify pricing before live use: this is a ceiling under those rates, not
a provider billing guarantee. The CLI's 32,768-token prompt setting is advisory.
To avoid trusting worker token estimates, each call reserves the full provider
context (1,047,576 input tokens) plus its enforced output cap (up to 512).
At 512 output tokens a live request needs **1,048,088 tokens and 2,099,248
micro-USD** of headroom. This intentionally rejects smaller budgets even for
short prompts. Defaults cover `max_calls` worst-case requests. Local scripts
use the same token admission check but settle to zero billable usage and cost.

The host reads final usage from the provider stream, not from worker claims.
A successful settlement releases unused headroom. Missing or inconsistent
usage, interruption or a lost reply retains the full reservation as uncertain;
it is not automatically refunded on restart. `budget` and member `usage` show
settled and reserved totals and the number of uncertain requests. Inspect
`attempts` in a private export to reconcile with provider records.

## Mid-turn DMs

`send(member_id, text, urgent=true)` uses the normal durable inbox. An urgent
DM may also appear as `private_notice` (quoted data) on a successful nonterminal
MCP tool return during a turn. The offer is not delivery. The gateway records
display when the same recipient and epoch submit the matching tool result in
an admitted prompt. The ordinary dispatcher then skips that event. A lost
return without display evidence leaves the DM queued for normal delivery.
Urgency can bypass earlier ordinary events, but never wakes a waiting member.
Notices are not board entries or copied handoff history. Kickoff answers are
suppressed if a notice was offered to prevent exporting a private reply.

## Checks

```sh
SMAT_TEST_MYSQL=1 SMAT_TEST_COPILOT=1 python -m unittest discover -s tests -v
node --test tests/*.test.mts
python -m probes.copilot.probe
```

The fault test kills the actual Python supervisor three times: after a recruit
commits, after the recruit container starts but before readiness commits, and
after a DM completion receipt is synced but before acknowledgement. Other tests
cover active pause/reload, competing budget reservations, absent usage, stale
leases, timer expiry, urgent delivery and stopping an active/waiting team.
All tests use local scripts or mocked HTTP, never a paid model.
