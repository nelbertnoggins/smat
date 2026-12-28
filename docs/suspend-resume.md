# Stage 4: wait, wake and private session recovery

`wait` stops a member's compute, not its membership. `wake` ends a specific
wait early. Neither operation creates a new peer, transfers a private session
or releases a claim. Every peer has the same tools.

## Offline demonstration

Follow the [Stage 1 setup](single-worker.md) for Python 3.12, MySQL 8.4 and
Git. For real CLI sessions, also install Node 24 and the pinned Docker worker.
Finish older runs before migrating. The Stage 3 worker loads the new tools
from the host; the image does not need rebuilding.

```sh
python -m smat migrate
python -m smat run --provider scripted-wait --goal 'Check wait and wake' \
  --concurrent 2 --cumulative 2 --max-calls 10

# Real Copilot CLI, local scripted provider, no paid inference:
python -m smat run --runtime copilot --repo . --provider scripted-wait \
  --goal 'Check wait and wake' --concurrent 2 --cumulative 2 --max-calls 10
```

A recruits B and waits for up to 30 seconds. B looks up A's wait ID, sends a
private message, wakes A with a reason and retires. A checks its private
pre-wait marker and tool result, receives the recruitment outcome and the DM,
posts `SMAT_RESUME_OK` and retires. Expect 10 accepted requests, two retired
members (lease epochs 2 and 1), no pending events and `stop_reason: turn_complete`.
The Copilot demonstration creates [private retirement archives](board-retirement.md#cleanup-and-archives).

## Peer tools and scheduling

- `wait(duration_ms, reason?)` is self-only. Supply a positive integer that ends
  strictly before the run deadline. `reason` is optional private text up to
  2048 characters. The receipt contains `wait_id` and `due_at` (Unix milliseconds).
  Use it as the last tool of a turn. A concurrent tool can cause `BUSY`; submit
  a new request after it finishes. Invalid inputs return `INVALID_REQUEST`.
- `members()` includes the public `wait_id` and `due_at` for peers in
  `suspending`, `waiting` or `wake_pending`. `send` accepts messages throughout
  suspension and restoration. **A DM does not wake a peer.**
- `wake(member_id, wait_id, reason?)` competes with the timer. The first
  transaction wins; all callers get the recorded cause (`peer` or `timeout`),
  not the private reason. The target gets the winning reason (≤2048 characters)
  as quoted data. An old wait ID cannot wake a subsequent wait (`STALE_WAIT`).
  An unrelated or terminal member returns `NOT_WAITING`. Use the same request
  ID only to replay a prior mutation with identical arguments.

The wait transaction revokes the caller's lease **before** returning the MCP
result. Copilot may try another request during cancellation; the gateway cannot
forward or charge it. The current delivery ends at the tool boundary. The
host cancels ACP, removes the worker and checks the private Copilot journal for
the matching completed wait in an isolated, read-only verifier. Only then does
the controller confirm the checkpoint and release the permit. An early wake
is recorded during suspension but cannot bypass this check.

Pending wakes are ordered by their committed inbox sequence. They take priority
over new recruits, without preempting existing permits. If a team fills all
permits, a peer must wait or retire to release one; the absolute deadline still
wins. All-waiting teams keep their timers. A resume reserves one permit and
increments the lease epoch once. A new container mounts only that member's
volume, skips checkout and uses ACP `session/load` with the **original** session
ID. Model and tool access stay disabled until the dispatcher sees the saved wait
result again. The first turn delivers the wake event, followed by the ordered
backlog, one event per turn. A failed load never calls `session/new`.

## Restart at a wait boundary

Use the run ID printed on stderr. `status` and `export` include `waits` with
wait IDs, epochs, deadlines, checkpoint and resume times, causes and failures.
`events` shows the sequence without private reasons, DMs or session contents.

```sh
python -m smat status RUN_ID
python -m smat events RUN_ID
# Only if the original foreground process died; pass the original provider:
python -m smat recover RUN_ID --repo . --provider scripted-wait
```

`recover` is a foreground command, not a peer tool or an operator pause/resume.
Use the same host, database, repository revision, pinned image and provider.
Specifying `openai` explicitly re-enables **paid** inference for a prior OpenAI
run. A MySQL advisory lock excludes another foreground supervisor. Recovery
requires a running run with all previously launched, nonterminal members at
`suspending`, `waiting` or `wake_pending`. Unlaunched admissions are preserved.
The supervisor removes abandoned writers for a suspending member, verifies the
journal, reconciles the pending checkpoint and scans overdue timers. It cannot
extend the deadline or reset the call count. A fake runtime has no disk journal;
only its already committed checkpoints can survive a process exit.

Verification and reload use bounded retries. Missing or ambiguous evidence is
not a successful wait. After exhausted recovery, `CHECKPOINT_FAILED` fences the
member, closes its claims and notifies live peers. If none remain, the stop
reason is `checkpoint_failed`. The failed volume is retained for inspection;
normal shutdown removes parked volumes. Keep the database, Docker volumes and
archives private. Inspect labels with `docker volume ls --filter label=smat.run=RUN_ID`
and remove abandoned volumes only after confirming no recovery is needed.

Crashes during unrelated active turns, launch, resume or retirement are outside
this recovery command. Do not restart them as fresh conversations. Use the
[interrupted-run cleanup procedure](single-worker.md#inspect-and-stop). General
crash reconciliation, pause controls and spend accounting belong to Stage 5.

## Verification

```sh
SMAT_TEST_MYSQL=1 SMAT_TEST_COPILOT=1 python -m unittest discover -s tests -v
node --test tests/*.test.mts
python -m probes.copilot.probe
```

The tests race two peers against an overdue timer, fill the worker cap, reject
stale leases and concurrent supervisors, and inject checkpoint failures. A
real CLI test kills the dispatcher after ACP cancellation but before checkpoint
confirmation. A new supervisor restores the original session, tool result,
private marker and untracked file in a replacement container.
