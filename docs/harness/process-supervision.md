# Stage 8: supervising Copilot peers in one application container

[Plan](plan.md#stage-8--supervise-member-processes-inside-the-container) · [Stage 7 findings](container-probe.md) · [Isolated runtime](../isolated/README.md)

**Experimental, for trusted tasks.** `--runtime process` runs the existing
MySQL-backed SMAT controller and supervisor inside the application container.
One peer starts; its MCP calls can create more peers up to the operator's
limits. Each runs the real Copilot CLI through ACP. No Docker socket, published
control port, per-peer container or SDK server is involved. This is not the
`/smat` skill or the packaged launcher. The fake and isolated modes still work.

## Reproduce the offline checks

Use a Linux Docker engine, Python 3.12 and the repository's Python requirements.
Build the [application probe image](../../probes/harness/README.md) from this
checkout. The test creates a private **internal** Docker network, a disposable
MySQL 8.4 service and two fresh volumes. It never mounts a signed-in home or
this checkout. Image pulls and the build may need internet access.

```sh
python3 -m probes.harness.build  # or add --archive /path/to/copilot.tgz
docker pull mysql:8.4           # if not already available
python3 -m probes.harness.process_test
```

[The host test](../../probes/harness/process_test.py) runs the
[three-peer scenario](../../probes/harness/process_scenario.py) with a scripted
loopback model. The script supplies tool decisions, not the controller. It is a
fault test, not evidence about model quality. It removes its containers, network
and volumes on exit. A hard interruption may require manual cleanup; look for
the `smat-stage8-` network and volumes labelled `smat.probe=true`.

### Observed on Linux ARM64, Copilot CLI 1.0.129

| Failure or transition | Required and observed result |
| --- | --- |
| A posts and searches, recruits B with copy; B recruits C fresh | B sees the approved board result; C doesn't. Three different native sessions. A retires after C starts. Both recruits continue. |
| B queues two urgent DMs for C and waits | No gateway display evidence, so two ordinary inbox turns. B's process exits before the wait is confirmed. |
| Kill the supervisor after C's first completion receipt, before SQL acknowledgement | The other processes disappear. A replacement supervisor in the same container loads C and acknowledges the original batch without prompting again. |
| C posts during the second DM; kill the whole container while B waits and C is active | The next container restores the same C, not B yet. The same post returns its committed receipt. No second note. |
| Send SIGTERM during that retry | Admission stops, compute drains and the run reaches `paused`. Another replacement resumes the same batch with an uncertainty warning. |
| C explicitly wakes B at the timer deadline | One cause, one resume, one wake delivery. Both peer and timer wins were observed across runs. B's original session includes the private wait reason. |
| Final state | Three unchanged member/session pairs and workspaces, A retired, B and C stopped, one `ONCE` note, two DM deliveries, no private markers in the export, no leftover peer processes. |

No paid inference was used. The offline model label `gpt-4.1` is only a fixture
identifier. Stage 7's separate login checks do **not** validate subscription
inference, rates or account continuity in this runtime.

## Using the foreground interface

Inside the application image, supply the existing `SMAT_DB_*` settings for a
private MySQL instance. Run `python -m smat migrate` before starting. Migration
007 allows unknown call counts and limits; it doesn't remove existing budgets.
Finish old runs before migrating. The outer operator must set `SMAT_IMAGE_ID`
to the immutable `sha256:…` ID actually used to launch the container. SMAT can
compare that value on recovery, not attest the image from inside the container.
Use `--init`, dropped capabilities, no privilege escalation, a read-only root,
writable `/tmp`, non-root UID:GID 10001:10001 and the resource/mount settings in
[the test launcher](../../probes/harness/process_test.py). Don't use host
networking or mount host credentials, a Docker socket or an SSH agent.

For now `/work` must be a trusted local Git repository with a committed HEAD.
Keep it read-only if possible. Each peer gets a separate shallow clone under
`/smat-home/tasks/RUN_ID/MEMBER_ID`, retained in place even after retirement.
The controller ignores uncommitted source edits. This is **not yet** Stage 9's
shared task clone, integration, non-Git workspace or continuation support.

Example in-container commands, with a fresh disposable home:

```sh
python -m smat migrate
python -m smat run --runtime process --provider scripted-wait \
  --goal 'Exercise wait and wake' --concurrent 2 --cumulative 2

# For a longer run, use another terminal with the same database settings:
python -m smat status RUN_ID
python -m smat pause RUN_ID       # wait for paused
python -m smat resume RUN_ID
python -m smat stop RUN_ID        # permanent, not a pause
```

`scripted`, `scripted-team`, `scripted-retirement` and `scripted-wait` are
local fixtures. `scripted-process` is private to the crash scenario. The
provider, model, image, harness version and `smat-only` permission profile are
pinned for the run. Keep the same database, home, `/work` and revision.

- **SIGTERM/SIGINT** request pause and exit after draining. Give the container
  time to stop. A live supervisor with an operator-requested pause stays up.
- **After loss or replacement**, run `python -m smat recover RUN_ID --provider
  scripted-wait` with the original provider. This acquires exclusive ownership,
  fences stale leases and reconciles members before dispatch. For a paused run,
  also issue `resume` in another terminal. Deadlines continue during downtime.
  Use `stop` before recovery for cleanup only. A failed session load never
  creates a replacement conversation for that member.
- Only a successful wait result, ACP cancellation, process cleanup and a matching
  stopped journal allow SMAT to seal a wait. Recovery requires that persistent
  confirmation and the original session. An interruption before sealing fails
  the checkpoint instead of reporting a successful wait.

## Provider and delivery limits

An experimental **untested live route** exists for `--provider copilot-login`.
It requires a separately authenticated dedicated home, `--model gpt-6-luna` or
`--model mai-code-2-flash` and explicit `--confirm-rate` with the exact current
Copilot multiplier on both start and recovery. Verify the account, offered model,
rate and permission to spend before use. The dispatcher checks ACP's selected
model, enablement and multiplier before prompting; absent or incompatible data
blocks launch. No automatic model or gateway fallback. The native CLI owns login;
SMAT cannot attest the billing account, guarantee no provider-side changes or
meter this route. Don't use it if you require those guarantees.

Direct mode has membership and wall-clock limits, **not** a hard inference
fence. It rejects `--max-calls`, `--max-tokens` and `--max-microusd`. Call counts
and budgets are null, not zero. A request can escape before cancellation. Use
[isolated mode](../isolated/runtime-hardening.md) for mandatory gateway admission.

The controller approves task text, explicit handoffs, current board references
and eligible **completed** ACP replies, not partial chunks, tool arguments,
reasoning, private messages or CLI home files. DM/wake exposure disqualifies
subsequent assistant text. Unsafe or oversized copies fail before admission.
There is no provider transcript or proof of urgent display. A completion receipt
without the answer can suppress duplicate inference but cannot recover the reply
text; it isn't added to approved history.

[Agensh receipts](../../third_party/agensh/delivery_receipts.ts) are scoped to
run and member under `/smat-home/receipts`. An incomplete batch can prompt again
with an uncertainty warning. A mutation key binds the batch, tool, canonical
arguments and occurrence number, so identical replay returns the SQL receipt.
Changed arguments, extra calls and other batches are distinct requests. This is
not exactly-once inference or deduplication of semantically similar actions.

## Process and trust boundaries

The [adapter](../../smat/process_runtime.py) uses an in-process ASGI client and
a private, temporary Unix socket per lease. Only the controller supplies the
bearer token and target run. The tools can't choose caller identity, operator
routes or model endpoints. The dispatcher denies unexpected permission requests;
only SMAT tools are advertised, no shell, independent subagent or GitHub writes.

A Linux [guardian](../../smat/guardian.py) owns each process group and acts as a
child subreaper. An inherited pipe detects supervisor death. It signals only
its own group and unreaped children and holds the member lock until cleanup.
No persisted PID or process-group number is used for recovery. The legacy
`container_id` field records an opaque process-instance ID, not a Docker ID.

All processes still share **one trusted UID**. The adapter strips database
settings and host overrides from child environments, but a same-user shell
could inspect processes, change receipts or use stored credentials. Separate
UIDs would require a privileged launcher or a separate service and protected
storage for the controller, database secrets and publication grants. The
non-root, capability-free image does not provide that separation. Do not trust
worker data as independent security evidence, run untrusted code here or grant
publication authority. Use stronger isolation for those tasks.
