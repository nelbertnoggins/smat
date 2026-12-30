# Stage 11.2 — Fixture and offline preflight

**Decision: keep the existing Docker engine.** The 6-CPU engine reported
12,526,452,736 bytes. Use **4 CPUs, 4 GiB and 512 tasks** for the application
with **1 starter, at most 6 concurrent and 12 cumulative peers, 1,800 seconds**
for the proposed trials. The observed six-peer peak exceeded the default 256
PID limit. Raising engine memory alone would not address that limit.

This is an offline capacity decision, not an autonomous team result or
permission to spend. See the
[separate live results](software-investigation-trial-results.md). Provider concurrency,
throttling, model choices, spend and quality were not measured offline. Use the
[trial conditions](stage-11-3-general-purpose-tasks.md#trial-conditions) and
obtain approval before sending data to a model or enabling public lookup.

## Fixture readiness

The private sandbox branch `fixtures/docs-ecosystem` has a single root commit,
`docs-ecosystem-v1` = `817bcbdd4106081a0e70bc5283b75abc59caf894dbd947a469c42793b59b52bb`.
`main` and `baseline-v1` still point at Dockday. The source map, reader questions,
checks and file hashes were frozen separately on `operator` at
`b3876b9cb23501ffa46cae16d278a3dcc2691ee0fdbc1dc14a17fb4ae47078bb`.
Do not give peers the sandbox clone, this guide, the assessment or prior runs.

- Export just the pinned tree with `git archive` into an empty directory.
  Verify the private manifest before mounting it read-only. SMAT imported
  exactly 14 files across five projects; the included API contract test passed.
  Keep this directory stable for A. Create separate inputs for B and C per the
  [transfer rules](stage-11-2-software-investigation.md#five-experiments).
- For C, a standalone SHA-256 repository with only the pinned commit, no
  remote and no operator history imported the same 14 files twice from a
  read-only Docker volume. The nested host bind did **not** reliably preserve
  ownership across remounts. Git refused that checkout. The launcher uses
  binds; the volume test verifies the importer, not a working launcher bind.
  For C, require a UID-preserving mount and repeat the import check as
  10001:10001 after a delay and remount. Do not disable Git's ownership
  check. Add only the approved files in a local child commit, record both
  IDs and verify the resulting manifest. See the [accepted handoff and
  mount checks](software-investigation-trial-results.md#5-implementation-handoff).

## Repeat the offline capacity check

Use the [launcher prerequisites](stage-11-launcher-skill.md#start-a-disposable-offline-example),
a Linux cgroup v2 engine exposing `memory.peak` and `pids.peak`, and a bind
root usable by UID 10001. Prepare the trusted application, `mysql:8.4` and
[runner](stage-11-1-autonomous-workspaces.md#configure-a-task) images first.
Use an existing runner, not a rebuild to add a missing tool. From the checkout:

```sh
python3 -m probes.harness.process_test --capacity
```

The [driver](../../probes/harness/capacity_test.py) pins local image IDs,
creates a temporary home, synthetic directory and MySQL on an internal network,
and replaces the app between phases. The [scenario](../../probes/harness/capacity_scenario.py)
uses actual Copilot CLI processes with scripted replies and the normal peer
tools. It does not use a login, paid prompts, sandbox data or public lookup.
Record new measurements if the images, engine or profile change. IDs tested:

| Component | Local image SHA-256 |
| --- | --- |
| App (Copilot CLI 1.0.129) | `0b27e0844632f0981d984b619a5fb03e64baa923d387fceaab28172824fa64ab` |
| MySQL | `40cbe63f35f4ebcf8261d4bf3eceabce8a7d0043fef38b36315206a0c91a60ea` |
| Runner | `c5cdd3b275a5bea5e57fab4a253837c79def81a1ddd9289bf0ae49bdba2d87bc` |

### Membership and recovery

- Both app profiles retained the CLI defaults `1/2/3`. Replaying solo and
  one-recruit decisions under `1/3/5` and `1/6/12` on each profile admitted
  exactly one and two peers respectively. The task and recruitment text
  matched after excluding the CLI timestamp and generated peer ID. No extra
  admissions on wait, wake or retirement.
- At six active peers the supervisor paused after a committed post. After app
  replacement the same six peer/session pairs returned; replay left exactly
  one post. The seventh simultaneous admission was denied below the lifetime
  limit. One peer waited, a recruit used that slot, and a requested wake
  stayed queued until retirement. Seven retirements in total, 12 distinct
  admissions and a thirteenth denied with a free slot. No failed launches,
  pending work or surviving peer processes.
- Two five-second commands overlapped by their monotonic timestamps; a third
  request was denied. Both receipts matched the shared tree. This tests
  contention and cleanup, not a CPU-heavy build.

### Resource observations

| Component / phase | Peak MiB | Peak tasks incl. threads | CPU throttled periods / periods | Throttled time |
| --- | ---: | ---: | ---: | ---: |
| Default app controls | 601.8 | 100 | 0 / 191 | 0 ms |
| Raised app controls and six peers | 870.3 | 297 | 2 / 209 | 86 ms |
| Replacement through admission 12 | 853.0 | 295 | 4 / 287 | 395 ms |
| MySQL | 484.6 | 44 | no quota | 0 ms |
| Concurrent runner jobs | 12.1 and 11.8 | 7 each | 0 / 4 each | 0 ms |

No observed OOMs, OOM kills or PID denials. The larger app peak plus the
individual database and job readings sum to about 1.35 GiB, **not** a
simultaneous engine peak. Job counters were read inside each command before
exit. These figures exclude Docker overhead and other workloads. Monitor
live usage; a short scripted workload does not bound real research or builds.

**Go: blocked: toolchain.** The same offline runner could not find `go`, so
there is no version or build result. The probe supplied a dependency-free
`main.go`; downloads and automatic toolchain switching were disabled. Public
lookup would not enable package installation in a command. No image changes.

For an approved trial set `SMAT_APP_CPUS=4 SMAT_APP_MEMORY_GIB=4 SMAT_APP_PIDS=512`
on [application startup](stage-11-launcher-skill.md#set-application-limits-on-the-host).
Check the reported limits. Pass `--initial 1 --concurrent 6 --cumulative 12 --seconds 1800`
for each start and continuation. Do not change product defaults, recruitment
guidance or capacity during a run.
