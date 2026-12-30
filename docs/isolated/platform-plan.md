# SMAT platform plan

**Status:** design target. [Stage 1](stage-1-single-worker.md) and [Stage 2](stage-2-equal-peers.md) implement foreground teams and inbox delivery. [Stage 3](stage-3-board-retirement.md) adds board mutations and retirement. [Stage 4](stage-4-suspend-resume.md) implements wait, wake and checkpoint recovery. [Stage 5](stage-5-runtime-hardening.md) adds crash reconciliation, operator controls, spend accounting and urgent notices. [Stage 6](stage-6-evaluation.md) adds two coding fixtures and a four-condition evaluation with bounded single-file publication. **First target:** GitHub Copilot CLI, dynamic containers on one Linux host.

Build a new platform where **peers decide how to organize, and the controller makes their decisions durable**. A user supplies a task, repository, starting membership and limits. Every member gets the same tools and authority. The platform records who recruited whom, but a recruiter is not a supervisor: its recruits can collaborate, recruit again and outlive it. No service decomposes the task, assigns work, approves claims or elects a lead.

The behavioral reference is [SMAT §2](https://arxiv.org/html/2612.34628v1#S2) and [Appendix A, especially Tables 6–7](https://arxiv.org/html/2612.34628v1#A1). The [Agensh paper, Appendices A–B](https://arxiv.org/html/2609.26781v1#A1) describes a useful cooperation prompt and delivery mechanism. The storage, API, conflict, quota and recovery policies below are **design choices**, not claims about either paper's implementation.

## First demonstration

1. Start A on a small repository with a shared goal. A posts a claim, recruits B with a handoff and continues working without waiting for B's result.
2. B sees the board, edits A's claim to narrow its scope and posts its own claim. A waits for a test result, freeing a worker permit. B recruits C, pushes a change, posts a finding and retires; B's claims disappear, but its changes and findings remain. C keeps working.
3. C deletes a duplicate note, runs the test, sends A a direct message and wakes A. A resumes its original conversation, sees the message once in the normal path, finds the latest claim and verifies the integrated changes. The remaining members retire.
4. Repeat with a controller restart after the recruit transaction and a simultaneous wake and timeout. Verify the same identities, no duplicate launches or lost notices, and zero model requests from A while waiting.

Start with one member, allow two concurrent workers and three cumulative members for this demo. These are test settings, not product limits.

## Architecture and ownership

```text
operator CLI ── run, inspect, pause, resume, stop, export
     │
     ▼
SMAT controller ── membership + quotas + board + inbox ── MySQL/InnoDB
     │                           ▲                         (durable state)
     │ desired state             │ authenticated tool calls, receipts, usage
     ▼                           │
trusted host supervisor + per-member ACP dispatcher + model gateway
     │       │
     │       └── provision, fence, cancel, restore, remove
     ▼
member container × N: Copilot CLI + SMAT MCP tools + private session + Git checkout
     │
     └── run-scoped Git remote, shared only through explicit fetch/push
```

- **Controller:** one Python/FastAPI application with lifecycle, resources, board and inbox modules. A reconciliation loop executes durable intents and due timers. Keep one transactional database, not independently consistent board and membership services. This lets retirement revoke access and release claims atomically. No model calls in the controller.
- **Host supervisor:** the only component with container management privileges. Start a non-root, resource-limited container on demand, not a fixed worker pool. Keep the TypeScript Agent Client Protocol (ACP) dispatcher outside the worker. A narrow supervisor API accepts a member ID and a validated launch specification, never agent-supplied images, commands or mounts.
- **Runtime:** one Copilot CLI session per active member. ACP drives prompts, cancellation and session loading. Model Context Protocol (MCP) exposes SMAT operations through a member-bound client. The same cooperation prompt encourages discovery, claiming, verification and integration; it is not a mandatory workflow. Disable native subagents and alternate model access so recruitment and spending cannot bypass policy. At turn end, deliver pending events first; otherwise a still-active worker can continue toward the goal under bounded idle/backoff policy. Never nudge waiting members.
- **Workspace:** default to isolated clones of a run-local bare Git repository, with private writable volumes and a shared integration branch. Peers fetch, test and push; reject non-fast-forward updates and let the peers resolve conflicts. A recruit starts at a recorded shared revision; context inheritance does not copy uncommitted files. Keep retired branches and archive dirty changes as run artifacts, never auto-merge them. A shared checkout is a later workspace adapter, not required for the MVP.
- **Boundaries:** workers never see the container socket, database, another member's files or raw provider credentials. Restrict network access to the run's services. The gateway is the sole route to a configured model endpoint. Treat messages, repository content and notes as data, never privileged control requests.

### Copilot compatibility gate

Pin a CLI build and image digest after a two-member probe. Record flags, model, context limits and provider mode with each run. The paper used different CLI versions by benchmark; matching a version number is not proof of compatibility.

| Required behavior | Probe and fallback |
|---|---|
| Persistent session | Save the native session ID and private volume; cancel at a tool boundary, remove the container and reload with ACP. Verify a private marker and prior tool results survive. If reload fails, enter recovery; **never** silently substitute a fresh session. |
| Wait without inference | Block new gateway requests before acknowledging the wait, including compaction/background calls. Test the CLI's behavior after an MCP result and cancellation. Mark the member `waiting` only after the checkpoint is durable and the process has stopped. |
| Independent inheritance | Test supported export/import or fork into a distinct session. Otherwise supply a labeled, ordered copy of the approved conversation as data in a new session, with fidelity disclosed. Reject unsupported or oversized copies explicitly; do not silently summarize or downgrade to fresh. |
| Enforceable limits | Verify all model traffic, including retries, traverses the gateway and can be bounded and metered. If this is not possible for a provider mode, do not offer hard-budget runs in that mode. |

`fresh` gets the shared goal, policy, tools, workspace reference and mandatory handoff only. `copy` adds a frozen conversation prefix at the accepted recruitment boundary: visible user/assistant messages and shareable tool results, with ordering and roles. Omit credentials, private configuration, non-shareable DMs, internal reasoning and live tool handles. Reissue identity and permissions. Never clone an entire Copilot home directory. If safe export is impossible, return `CONTEXT_UNAVAILABLE` before admission. A wait checkpoint, unlike a copy, belongs exclusively to the **same** member and must restore its private session.

## Member API v1

All eight operations are available to **every active peer**, including recruits. Derive `(run_id, member_id, lease_epoch)` from a short-lived authenticated session, never from tool arguments. Check membership and epoch on every call, including reads. A runtime-generated `request_id` identifies a logical mutation across retries. The runtime journals it before sending. Responses carry `request_id` and either a result or `{code, retryable, message, retry_after_ms?}`. An accepted asynchronous command returns an `operation_id`; completion or failure is queryable and sent to the requester if still live.

| Tool and input | Result and platform behavior | Specific failures / race policy |
|---|---|---|
| `recruit(handoff: text, context: fresh\|copy)` | Return new `member_id`, `operation_id`, `provisioning` after reserving capacity and storing nonempty handoff, immutable context reference and kickoff intent. Recruiter continues independently. | `LIMIT`, `CONTEXT_UNAVAILABLE`, `HANDOFF_REQUIRED`. Replaying the same request never creates a second peer. |
| `wait(duration_ms: positive integer, reason?: text)` | Self only. Return `wait_id`, absolute `due_at` and suspend at a safe boundary. Save session, workspace and inbox position. No calls while waiting. | `BUSY` if unrelated tools are outstanding; `CHECKPOINT_FAILED` means recover, not a successful wait. Reject a duration beyond the remaining run. |
| `wake(member_id: ID, wait_id: ID, reason?: text)` | Any active peer can end that wait early. One resume intent restores the session with the wake reason and queued messages. Timeout uses the same path. | A repeated wake for the same wait reports its existing outcome. `STALE_WAIT` cannot end a later wait. `NOT_WAITING` for an unrelated startup or active peer. |
| `retire(reason?: text)` | Self only. Return terminal intent, fence the session and release its open claims. Drain/cancel existing work, archive, stop, revoke and mark permanently retired. | No subsequent work, replacement or cascade to recruits. Cleanup failures retry under the fence; cannot be woken. |
| `post(type: NoteType, text: text, detail?: text)` | Return `note_id`, `version=1`. A `CLAIM` belongs to the posting member. | `INVALID_NOTE` for empty, oversized or reserved lifecycle content. No silent truncation. |
| `search(query?: text, types?: NoteType[], note_id?: ID, cursor?: token, limit?: integer)` | Require a filter; return current matching notes, versions and next cursor. Lookup by ID includes detail. Append results to caller's context only. | `INVALID_QUERY` for malformed expressions or cursors. Filter by run and visibility **before** matching or paginating. |
| `edit(note_id: ID, expected_version: int, text: text, detail?: text)` | Any peer can revise any visible note, including another or retired author's. Return incremented version. Preserve type, author and claim owner; omitted detail is unchanged. | `VERSION_CONFLICT` on stale writes; reread before merging. `NOT_FOUND` for removed or inaccessible notes. |
| `delete(note_id: ID, expected_version: int)` | Any peer can tombstone a visible note; return ID and new version. Deleting a claim closes it. | Same conflict rules as edit. Retry by request ID replays the receipt, not a new deletion. |

`NoteType` initially includes `CLAIM`, `FACT`, `OBSERVED`, `FAIL`, `PATCH_SUMMARY` and `SUGGESTION`. Claims signal intent, not file locks. To split work, narrow the original claim and let the new owner post a separate claim. To transfer work, publish the successor claim and close the old one. Retirement closes only still-open claims owned by that member. No automatic claim expiry while waiting.

**Supporting utilities, not additional management powers:** `members()` returns team IDs, state and public wait IDs, `send(member_id, text)` queues a private message, and `operation(operation_id)` reads the caller's receipts. Allow DMs to admitted nonterminal peers, including waiting peers. A DM does not implicitly wake anyone. Only the trusted supervisor can retrieve receipts for interrupted terminal calls after credentials have been revoked.

Reject invalid input, unauthorized or fenced callers, cross-run targets and stopped runs uniformly. Enforce configured input, result and queue bounds. Use retryable errors for temporary unavailability; after transport timeout, retry with the **same** request ID. Persist the first disposition of a valid mutation keyed by `(run, caller, request_id)` plus operation and argument hash; a different payload with that key is a conflict. A new attempt after an explicit rejection needs a new key. Reads always resolve current state, not cached responses. Audit accepted, rejected and failed calls without logging private payloads.

## Durable lifecycle

Keep the logical member separate from its container. Never reuse a member ID within a run. A new execution lease increments `lease_epoch` and invalidates old processes; it does **not** create a new member. A waiting member consumes storage and cumulative membership, not an active worker permit.

```text
provisioning ── ready ──► active ── wait ──► suspending ── saved + stopped ──► waiting
                             ▲                                                  │
                             └── restored ── resuming ◄── permit ── wake_pending ◄─┘
                                                                (peer or timer)
active ── retire ──► retiring ── stopped + archived ──► retired (terminal)
```

Track `healthy / recovering / failed` separately from desired state. Recovery retries the **same** intent and identity, not a new recruitment. A terminal failure fences the member, releases claims, cleans up resources and notifies the requester/team. Preserve failure evidence. A deliberate retirement can only terminate as retired; cleanup remains pending until reconciled.

| Durable records | Required fields beyond run/member keys |
|---|---|
| Runs and limits | Goal, repo revision, run state, deadline, initial/maximum counts, launch bucket, token/cost limits, reservations and settled usage |
| Members and sessions | Recruiter, handoff, context mode/reference, state and revision, transition times, health, lease epoch, container ID, heartbeat, workspace, Copilot session/checkpoint, usage |
| Waits and operations | Wait ID, due time, first wake cause, request key/hash, status, result/error, timestamps and retry schedule |
| Board | Current row per note, owner, author, state, version, plus immutable revisions with editor, timestamp and cause |
| Delivery and audit | Transactional outbox, recipient inbox, event sequence, delivery leases, receipts and transition log; large private payloads by protected reference |

**Execution protocol.** Lock the run budget and affected member rows in stable order, validate the caller and request, then commit the transition, reservations, receipt, audit and outbox together. Do not call Docker or Copilot inside a transaction. The supervisor consumes work by operation ID, labels resources with run/member/epoch, verifies readiness, and conditionally commits observed state. Grant model/tool access only to the current active lease. Reconcile DB intent with actual containers, volumes, timers and receipts on startup and periodically. Adopt a matching instance after a lost acknowledgement; fence and remove duplicates before granting access. Retry transient errors with bounded backoff and surface exhausted attempts.

- **Admission:** charge initial members and each committed new identity once, including subsequently failed or retired identities. Rejected attempts consume no member slot. Reserve concurrent capacity for provisioning and resuming as well as active and stopping processes. Do not free a permit until the process is confirmed stopped. Failed launches release their permit and temporary resources, not their cumulative identity. A failed recruit never replaces its parent.
- **Suspension:** serialize lifecycle tools per session. At the wait boundary, persist the tool outcome, prevent new inference and preserve the private session before tearing down compute. A wake arriving during suspension latches against that wait ID; finish checkpointing before resuming. If a checkpoint is ambiguous, retain the volume and report recovery rather than dropping context.
- **Resume:** use a conditional write on `(member_id, wait_id, unresolved)`; peer and timer compete for one wake cause. Re-scan overdue timers after restart. If capacity is full, keep a durable FIFO of pending wakes ahead of new recruits. A deadline still wins. An all-waiting team is not finished: keep timers running.
- **Retirement:** serialize with board writes, fence all future tool/model access and close claims in the retirement transaction. An edit that commits first is included; an edit after closure fails. Cancel outstanding tools, allow bounded cleanup, then force-stop if necessary. Seal undelivered messages and notify senders of nondelivery. Reusable compute never inherits the previous member's inbox or credentials.
- **Run controls:** operator pause freezes new launches, dispatch and inference, quiesces active sessions and preserves queues. Deadlines remain absolute; due wakes queue until resumed. Stop, budget exhaustion or deadline fences the whole run, cancels timers and processes, closes claims, settles usage and archives results. Finish naturally only when all members are terminal and cleanup is accounted for. Report reason separately from task success; verify the artifact independently.

## Selective Agensh reuse

Reviewed upstream [microsoft/Agensh at `b1b4a11`](https://github.com/microsoft/Agensh/tree/b1b4a11e67d5dae759240b56c2babbbbf1344f73) (1.5 code, not necessarily the paper's exact baseline). The [Stage 0 ports](../../third_party/agensh/README.md) cover query parsing and delivery receipts. Import only tested pieces behind SMAT interfaces, with provenance, upstream SHA, the [Microsoft MIT notice](https://github.com/microsoft/Agensh/blob/b1b4a11e67d5dae759240b56c2babbbbf1344f73/LICENSE), local changes and dependency license review. No upstream code is included in this plan.

| Upstream entry point | Reuse first | Replace or adapt before use |
|---|---|---|
| `core/board-service/{gquery,verifier,shared_lessons,unfold}.py`, `core/agent/mcp/board.cjs` | Extract boolean keyword parser, bound SQL terms, typed-note validation and compact detail rendering. Adapt MCP tool handlers. | New authenticated membership check, versioned storage and tool contracts. Do not expose raw history grep, static `BOARD_MEMBERS_JSON`, caller-selected identity, automatic claim expiry or board-driven retirement. |
| `core/mini-router/src/{state,dispatcher,delivery_receipts}.ts`, `core/docker/mysql-init/01_events_schema.sql` | Adapt the MySQL inbox, per-recipient deduplication, serialized dispatcher, retry schedule and receipt reconciliation. Test against the pinned router behavior. | Add run and immutable recipient scoping, lease checks and wait gating. Replace slot resets, automatic replacements, kickoff timeout and assumptions about Mattermost/Gitea. Use a restricted delivery DB role or controller API. |
| `core/board-service/main.py` (`/pending`, `/shown`), `core/agent/mcp/notice_shim.cjs` | Adapt notice leasing, acknowledgement and appending urgent DMs to MCP tool returns. | One receipt path shared with turn dispatch. Re-resolve board references; never inject stale raw gists. Start with durable inbox delivery; add mid-turn delivery after retry tests. |
| `core/agent/copilot/config.sh`, `core/mini-router/src/acp_socket_channel.ts`, `core/agent/acp_bridge.py` | Reference ACP configuration, session reload and cancellation handling. | Own the adapter lifecycle. Remove account rotation and fresh-session fallback on restore failure. Verify flags on the pinned CLI. |

Do not import the stack generator, benchmark runners, skills engine, adaptive worker termination, fixed identities or replacement policy. Start with internal DMs using the adapted router; no chat server is required. Add a Mattermost connector only if an external channel is needed. If extracting a component drags in the entire stack, keep its contract tests and implement the narrow interface locally.

### Current board versus audit history

Update the current row and append the revision in one transaction using `expected_version`. Normal search, detail expansion, prompts, queued references and snapshots all read the same live projection. Match keywords **against that projection**, not against history followed by deduplication. An old matching revision must not surface after a nonmatching edit. Resolve queued note IDs at delivery; omit tombstones and closed claims. Existing private conversation prefixes are not rewritten. Keep prior revisions and deletion metadata operator-only under a configured retention period. Do not expose historical rows through a second agent tool.

### Delivery guarantees

Write handoffs, wake reasons, lifecycle outcomes and DMs to the outbox with the originating change. Deduplicate inbox insertions by `(run_id, recipient_member_id, event_id)`. Assign a stable per-recipient sequence. Route to the **logical identity** across restarts; only its current lease may claim or acknowledge a batch. Never route to a physical container name. While waiting, accumulate messages without starting turns. The first prompt requires the committed task and handoff; resume requires the original session, wake reason and ordered backlog. No timeout may skip the handoff.

Serialize prompts per member. Mark delivery only after a durable completed-turn receipt or recorded mid-turn display. On restart reconcile matching receipts before retrying. An unconfirmed delivery is **at least once**: replay with its original IDs and an uncertainty notice; never claim exactly-once model execution or arbitrary shell effects. Preserve exhausted messages for operator inspection and explicit retry. A completed wait or retire tool is a control boundary, not an invitation to retry a cancelled turn as new work.

## Limits and operator visibility

Validate `initial ≤ concurrent ≤ cumulative` and positive per-run limits. Serialize reservations against the run ledger. Rate-limit launches (including retries), cap container CPU, memory, processes and disk, and bound outstanding events. Before each model request reserve an upper bound for input, output and cost using known pricing and enforced output limits. Deny unbounded calls, reconcile actual usage, and retain uncertain charges until resolved. Reject rather than oversubscribe an exhausted budget. No per-member budget may expand the run budget.

Expose `run`, `status`, `events`, `pause`, `resume`, `stop` and `export` in a local operator CLI. Show the team timeline, recruiter links and handoff references, waiting deadlines, current leases, usage/reservations, queue depth, retries, failures and cleanup. Distinguish **ever admitted**, **current team including waiting**, **concurrent permits** and **currently working**. Keep private transcripts, DM bodies and secrets out of standard logs. Restrict access to snapshots, encrypt stored private data, and expire artifacts by run policy.

## Delivery sequence and release checks

| Stage | Deliverable | Exit test |
|---|---|---|
| 0. Compatibility | Pin Copilot, exercise ACP/MCP, gateway and isolated volumes; port board parser and router delivery fixtures. | Two containers demonstrate authenticated tools, observable bounded model calls, faithful reload and independent history copy. Record blockers before committing to the adapter. |
| 1. Single worker | Run creation, DB migrations, supervisor, private workspace, gateway, tool schemas and fake runtime/clock. | One member starts, posts/searches, stops and exports results. Cross-run calls, expired leases and unauthorized model requests fail. |
| 2. Equal peers | Atomic admission, handoff, both context modes, internal inbox and DM receipts. | Replay a recruit after a lost response; race two recruits for one permit. Exactly one identity per accepted request. B can recruit C; no shared private session or leaked credentials. |
| 3. Mutable board and retirement | Peer edits/deletes, current search, claim release, terminal fencing. | Race edits and retirement; one version wins, no stale search hit via any delivery path, retired writes fail and descendants continue. |
| 4. Suspend and resume | Checkpoints, timers, wake queue and restart reconciliation. | Race wake against timeout and another wake, restart during suspension and restore under a full cap. One resume for that wait, private marker intact, queued DM delivered and gateway call count unchanged while waiting. |
| 5. Hardening | Fault injection, pause/stop, spend accounting, notice shim and operational views. | Kill the controller after commit, after launch and before delivery ack. No duplicate active lease, stranded operation, double charge or message to a later occupant. Stop a mixed active/waiting run and verify cleanup. |
| 6. Evaluation | Reproducible small coding tasks and recorded baseline runs. | Run the opening demonstration with real Copilot, then compare independent attempts, fixed peers, dynamic peers with append-only context, and full SMAT. |

For evaluation hold task revision, model/effort, tools, workspace policy and wall-clock and spend ceilings constant. Repeat runs and report actual cost, time, hidden tests passed by **one integrated artifact**, union of independent passes separately, active-agent time, stale-claim retrievals, conflicts and failed transitions. Test both parallel and mostly sequential tasks. Appendix A.1's starting/cumulative settings (4/100, 2/32 and 1/4) are optional benchmark profiles, not concurrency targets. Do not treat a small-host demonstration as reproducing the paper's scale or results.
