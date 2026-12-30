# Stage 2: equal peers

Every member can recruit, including a recruit. A handoff starts a new conversation;
it doesn't grant the recruiter authority over another session. The foreground
supervisor launches admitted peers, not a preallocated pool.

## Run the offline demo

Follow [the setup instructions](stage-1-single-worker.md) for Python 3.12, MySQL 8.4
and a trusted Git checkout. For real Copilot also install Node 24 and build the
probe image. **Upgrading:** stop old runs first, apply the additive migration and
rebuild the worker image. Old exports remain readable; old runs cannot resume.

```sh
python -m smat migrate
python -m smat run --provider scripted-team --goal 'Check peer delivery' \
  --initial 1 --concurrent 3 --cumulative 3 --max-calls 13

# Same check through three real Copilot CLI containers, still offline:
docker build -t smat-worker:1.0.129 smat/worker
python -m smat run --runtime copilot --repo . --provider scripted-team \
  --goal 'Check peer delivery' --initial 1 --concurrent 3 --cumulative 3 --max-calls 13
```

The scripted provider has A post and search for a marker, recruit B with `copy`
and send B a DM. B checks the copied result and recruits C with `fresh`.
C checks that the marker is absent. Look for three different session IDs,
recruiter links A → B → C, `SMAT_COPY_CHECK`, `SMAT_DM_OK`, `SMAT_FRESH_OK`,
13 model requests, six `delivered` events and zero pending items. This checks
the platform, not task success. The default `scripted` mode still just checks
the board. Only `--provider openai --runtime copilot` uses paid inference.

## Contracts and limits

- All counts default to one: `1 ≤ initial ≤ concurrent ≤ cumulative ≤ 100`.
  The shared request limit and deadline still apply to the **whole run**.
  Each admitted identity, including failed launches, counts once. Provisioning
  and idle active members occupy permits. A failed launch frees its permit only
  after cleanup. `members()` gives the caller's ID and the run's member states.
- `recruit(handoff, context)` requires 1–2048 nonblank characters and `fresh`
  or `copy`. It returns `member_id`, `operation_id` and `provisioning`, not a
  peer's final answer. `operation(operation_id)` reads the requester's current
  launch outcome. The requester also gets a success or failure event. The run
  lock serializes capacity checks, identity, handoff, first inbox row, audit and
  mutation receipt. A retry with the same request ID replays the original result,
  even for a rejection; changed arguments conflict. Use a new ID for a new attempt.
- Both modes get a new lease, private workspace at the recorded revision, new ACP
  session, common goal, policy, tools and handoff. `copy` adds an ordered, frozen
  **quoted transcript**, not a native Copilot fork. The host records the goal,
  prior handoff, visible provider assistant text and successful board results.
  Never import raw worker history, internal reasoning, credentials, tool handles
  or private DM bodies. After sending or receiving a DM, subsequent assistant
  text is excluded from copies too. Oversized or unavailable copies return
  `CONTEXT_UNAVAILABLE` before admission (16 KiB rendered handoff budget).
  Keep secrets out of shared goals, handoffs and notes: peers can deliberately
  publish data. The platform is not a content redaction service.
- `send(member_id, text)` queues a private message (1–2048 characters, at most
  32 outstanding DMs per recipient) for another active or provisioning peer.
  `queued` is not an acknowledgement of delivery. Only the recipient's current
  lease can claim and acknowledge events. The first turn is always the committed
  kickoff. The same session then processes one event per turn in inbox order.
  No mid-turn injection. The inbox itself is the transactional delivery queue;
  there is no external broker or nontransactional publish step.
- On ACP `end_turn` the dispatcher writes an [Agensh completion receipt](../../third_party/agensh/README.md)
  under `SMAT_RECEIPTS_DIR` (default `~/.local/state/smat/receipts`), scoped to
  run and member. Use a private host directory outside worker volumes and source
  trees. MySQL acknowledgement precedes receipt deletion. Re-presenting a batch
  with a matching receipt skips inference. An interrupted claim without evidence
  can only be replayed with its original IDs and an uncertainty notice. This is
  **not** exactly-once execution or automatic process-crash recovery.

`status`, `events`, `stop` and `export` use the run ID printed on stderr. No
DM payloads, handoffs or transcripts are included in the timeline. `answer`
retains the first initial member's kickoff answer for compatibility; it is not
an integrated team result. The database holds private content in plaintext;
use a dedicated protected database and delete it after testing.

The foreground run closes once no launches, turns or deliverable events remain,
or on stop, deadline, request exhaustion or a fatal runtime error. Failed peers
retain undelivered records for inspection. [Stage 3](stage-3-board-retirement.md) adds
retirement and mutable notes, including live board references in copies.
[Stage 4](stage-4-suspend-resume.md) adds waiting and restart at a wait boundary.
Shared Git integration and hard spend limits remain future work.

## Checks

```sh
SMAT_TEST_MYSQL=1 SMAT_TEST_COPILOT=1 python -m unittest discover -s tests -v
node --test tests/*.test.mts
```

The integration tests race duplicate requests and two callers for the final
permit, verify failed launch accounting, and interrupt receipt handling between
ACP completion and MySQL acknowledgement. The latter check re-presents the DM
batch to the real dispatcher and verifies no additional model call.
