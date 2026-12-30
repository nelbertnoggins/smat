# Stage 3: mutable board and retirement

Every active peer can revise or remove shared notes, including someone else's.
Only the peer itself can retire. A retiring recruiter leaves its recruits,
non-claim notes and published findings in place.

## Offline demonstration

Use the [Stage 1 setup](stage-1-single-worker.md) for Python 3.12, MySQL 8.4, Git and
optionally Node 24 and the pinned Copilot worker. **Upgrading from Stage 2:**
finish previous runs first, then migrate. Old exports remain readable; queued
kickoffs from earlier versions cannot be resumed. The Stage 2 worker loads the
new MCP tool definitions from the host; no image rebuild is needed.

```sh
python -m smat migrate
python -m smat run --provider scripted-retirement --goal 'Review the draft' \
  --concurrent 2 --cumulative 2 --max-calls 10

# Same scenario through two real Copilot CLI sessions, still no paid inference:
python -m smat run --runtime copilot --repo . --provider scripted-retirement \
  --goal 'Review the draft' --concurrent 2 --cumulative 2 --max-calls 10
```

A posts a claim, a fact and a duplicate suggestion, recruits B and retires.
B edits the fact, deletes the duplicate, verifies the current board and retires.
Expect 10 accepted requests, two `retired` members, zero pending messages,
`stop_reason: turn_complete` and one `FACT` authored by A at version 2 with
text `SMAT_REVIEW_OK`. The initial turn ended with a tool, so `answer` is null.
`outcome` describes admission, not current membership; check `state`,
`retiring_ms` and `retired_ms` for retirement progress.

## Peer tools

- `edit(note_id, expected_version, text, detail?)` replaces the text (1–2048
  nonblank characters). Omit `detail` to preserve it, pass null to clear it,
  or supply up to 8192 characters. Author, type and claim owner never change.
- `delete(note_id, expected_version)` removes the note from the live board.
  Both writes return `note_id` and the next `version`. On `VERSION_CONFLICT`,
  search by ID, merge and submit a new request. A removed, closed or inaccessible
  note returns `NOT_FOUND`. Retrying the same mutation ID and arguments replays
  its original disposition, not another write. Revisions are database-only.
- `retire(reason?)` is permanent. The optional reason (≤2048 characters) stays
  in the database, not the team timeline. Publish work and send messages first.
  On acceptance the controller commits `retiring`, revokes tool and model access,
  closes only the caller's visible claims and records a receipt in one transaction.
  An edit that wins the lock first is included in the closing revision. A retired
  caller cannot retry, even after losing the response. No replacement is launched.

Search, ID lookup, export and copied tool references use current notes, not
revision history. A copy freezes the ordered conversation and the IDs of its
matching notes. When claiming the kickoff, including on replay, the controller
rechecks those IDs against the original filters. It omits removed and nonmatching
hits, never adds unrelated new hits, and refreshes versions and details. This
also applies to later generations of copies. If an edit **after admission** makes
the copy exceed 16 KiB, `refresh_by_id` supplies the remaining live IDs instead
of stale or truncated text. Existing private prompts are not rewritten. Plain
text written by peers (including quotations in DMs) is not a board reference.

## Cleanup and archives

The retirement tool completes the current dispatched turn. Other pending inbox
items are sealed; live senders of undelivered DMs receive a `nondelivery` event
with the original event ID, not the body. A retiring worker still holds its
permit until cleanup completes. A retired member still counts toward cumulative
membership. Run-wide stop does not overwrite either retirement state.

The supervisor cancels the turn, stops the container and saves `/member/work`
(including `.git` and untracked files) before removing the container and volume.
The fake runtime has no files to save. Copilot archives are private host files:

```text
${SMAT_ARCHIVES_DIR:-$HOME/.local/state/smat/archives}/RUN_ID/MEMBER_ID.tar
```

Use a protected directory outside the repository and worker volumes. Treat the
contents as sensitive, untrusted data. Never unpack directly into a checkout.
No automatic merge, shared Git service, archive expiry or disk quota is provided.
Only explicit retirement archives the checkout in this stage. Delete archives and
the disposable database when no longer needed.

Archive and removal each get up to three attempts. If archiving fails, the
supervisor preserves the volume and reports an error rather than confirming
retirement. Inspect `status`, `events` and resources labeled `smat.run=RUN_ID`.
Use [Stage 5 recovery](stage-5-runtime-hardening.md#interrupted-supervisor) for interrupted retirement.
[Stage 4](stage-4-suspend-resume.md) adds waiting, waking and checkpoint reconciliation.

## Checks

```sh
SMAT_TEST_MYSQL=1 SMAT_TEST_COPILOT=1 python -m unittest discover -s tests -v
node --test tests/*.test.mts
```

The tests race editors and retirement, check scoped visibility and replay,
exercise nondelivery and permit accounting, inject archive failures and verify
an untracked file survives in only the originating worker's archive.
