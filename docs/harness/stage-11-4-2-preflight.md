# Stage 11.4.2 — Native npm bridge preflight

[Trial design](stage-11-4-2-native-dependencies.md#approved-baseline-external-docker-bridge) · [Mediated comparison](stage-11-4-1-javascript.md#development-without-a-complete-lock)

**Three scripted workflows passed on an external Docker bridge and replayed
without a network.** These are operator commands in disposable containers,
not SMAT team results. A later [broker preflight](#broker-preflight) repeated
the locked build through SMAT without live inference. The separate budget control failed
as expected: an ordinary command's 192 MiB scratch filesystem filled before
`npm ci` finished.

## Setup

- SMAT `d9903fc`, synthetic Dispatch desk `a7fe835`, original faulty source,
  stock Linux ARM64 runner `c5cdd3b275a5`. The operator confirmed a unique
  lookup from the bridge in the upstream DNS filter. HTTPS to the npm registry
  returned 200. This shows the observed path, not enforcement against other
  destinations or evidence about each subsequent request.
- Fresh user-defined outbound bridge per connected case. No published ports,
  controller, database, Docker socket, operator home, mounts or supplied
  credentials. Proxy environment variables cleared. Non-root UID 10001,
  read-only root, no capabilities or new privileges, one CPU, 96 PIDs,
  **3 GiB memory and 2 GiB tmpfs** (the existing environment-job budget).
  No SMAT acquisition, URL processing, resolver or per-package tool calls.
- Same operator-supplied Node 24.19.0 and npm 11.17.0 as the earlier offline
  controls. Only Node, its npm link and bundled npm files, not modules or
  registry metadata. Empty cache and no `node_modules` each time. Public npm
  registry, no audit, funding or update notifications. One observation each;
  timings exclude container setup. Not a frozen registry or a benchmark.

## Outcomes

| Input | Native resolution | `npm ci` connected | `npm ci` offline | Connected cache | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original lock | Not needed | 2.741 s | 1.141 s | 16.9 MiB | 496.8 MiB |
| Delete only the lock | 25.343 s | 2.702 s | 1.049 s | 211.8 MiB | 818.1 MiB |
| Update React and React DOM together | 0.769 s | 2.758 s | 1.041 s | 33.1 MiB | 512.5 MiB |

Cache is `du -sb` after build, not download volume. Peak is the connected
container's cgroup memory peak including tmpfs. Offline times are from a
second stock container, not a repeat in the warmed project. The much larger
cache after fresh resolution matters for storage and replay. There are no
SMAT per-object traffic receipts here. Network bytes, autonomous tool calls,
operator savings and model costs are not measured.

1. **Frozen:** no changes to the committed manifest or lock. A separate
   offline reference seeded from the 95 previously verified tarballs also
   built the same output, with no use of that reference cache on the bridge.
2. **Create:** `npm install --package-lock-only` regenerated the original lock
   byte for byte (`efcc4350ca44…`). The equality is an observation, not a
   requirement for later resolutions.
3. **Maintain:** `npm install --package-lock-only --save-exact react@19.2.5
   react-dom@19.2.5` updated the direct pair from 19.2.4. Only root requirements
   and these two package records changed in the lock, including the new React
   peer requirement. The JS hash changed from `a8bdc551d8a9…` to `78134cdda79b…`.
   This is a compatibility exercise, not a security advisory. Unlike the prior
   single React metadata probe, this requests a matching pair.

Every case followed resolution with `npm ci` while connected to fetch the
archives. All 146 locked packages had public npm URLs and SHA-512 pins. All
95 installed entries matched the lock on version and integrity; `npm ls --all`,
two project tests, TypeScript and Vite passed. npm warned that esbuild's
postinstall was not covered by `allowScripts`; no manual approval or override.
Do not infer lifecycle script coverage from a passing build.

For each case, destroy the connected container and bridge. Transfer only
`_cacache` and the two package files into fresh copies of the original source.
Run `npm ci` with `npm_config_offline=true` and Docker networking disabled,
then repeat the checks. No `node_modules`, build outputs or startup scripts
copied. The stock replay and separate offline Chromium evaluator reproduced
all manifest, lock, JS, CSS and HTML hashes for their respective inputs.
Chromium 156 smoke passed. The held-out evaluator reproduced **four expected
ordering mismatches in 12 scenarios** with no browser errors. Dependency
success is not a repair of the original regression.

## Can the stock image start cold?

Yes, with the larger job budget. A separate bridge control first verified that
Node and npm were absent. A script downloaded the official Linux ARM64 Node
archive (30,553,480 bytes), checked the [existing operator pin](../../probes/harness/node_scenario.py)
and extracted it into `/tmp` without elevation. Ready in 5.62 s; clean install
2.81 s. Tests and build passed with the frozen output hashes. Final scratch
use 299.3 MiB, peak memory 579.1 MiB. This proves bootstrap feasibility, not
that a peer will select the same release, source or verification method.

In contrast, a fresh **offline** run with the smaller Node/npm subset,
locked cache and ordinary 512 MiB memory / 192 MiB scratch left only 42 MiB
free before install. `npm ci` failed `ENOSPC` with the filesystem at 100% and
337 MiB peak memory. The cache and `node_modules` together needed about 88 MiB
on successful runs. This is a local capacity limit, not a registry failure.

## Playwright: installation is not verification

Separate scripted control for [trial 8](stage-11-4-2-native-dependencies.md#trials-and-scoring),
using the [Playwright agent CLI instructions](https://playwright.dev/agent-cli/installation).
Same stock Debian 13 ARM64 container, runtime, DNS-filtered bridge and larger
job budget as above. UID 10001, no capabilities, no new privileges, read-only
root, writable `/tmp`. No administrator credentials or OS changes. Install
`@playwright/cli` locally under `/tmp/cli` **outside the fixture**: `latest`
resolved to 0.1.27 with Playwright 1.67.0-alpha-2026-12-17. This is not the
project's locked `playwright-core` 1.58.2, which still runs its smoke test.

| Step | Observed result |
| --- | --- |
| `playwright-cli install-browser --with-deps` | Exit 1 in 1.18 s. Announced dependency installation and switching to root. `su: Authentication failure` **before** installing packages or downloading a browser. No password supplied. |
| `playwright-cli install-browser chromium --only-shell` | Exit 0 in 23.28 s. Chrome Headless Shell 160.0.8195.19 (revision 1259, 128.2 MiB reported) and FFmpeg (1.9 MiB). Browser directory 291.7 MiB expanded. |
| Run the shell on stock Debian | `ldd` reported 19 missing shared libraries including GLib, NSS, X11 and ALSA. Even `--version` exited 127 at `libglib-2.0.so.0`. |

The stock result is a launch check for **this** shell, not a contradiction
of the [earlier library count](stage-11-4-1-javascript.md) for Debian's
Chromium 156. The agent CLI's successful browser-only exit did not establish
host compatibility.

### Offline test with identical browser and build

Use the actual frozen project, its native install and production build. Set
`CHROMIUM_PATH` explicitly to the **downloaded** executable, not the
preinstalled Chromium in the separate evaluator. Verify identical browser
(`0841865bba63…`) and application JS (`a8bdc551d8a9…`) hashes before each
run. Fresh containers, no network except loopback, same UID, one CPU, 3 GiB
memory, 2 GiB scratch and 128 MiB shared memory. `npm run smoke` starts a
local Vite server and checks actual browser interactions. The initial
96-PID evaluator attempt stalled until the outer timeout. Repeat with an
18-second smoke timeout, Playwright logs and cgroup counters:

| Image | PID limit | Missing libraries | Peak PIDs | Project smoke |
| --- | ---: | ---: | ---: | --- |
| Stock | 96 / 256 | 19 | 33 each | Both failed before browser startup |
| Browser-equipped evaluator | 96 | 0 | 96 | `pthread_create` failed, one `pids.events` limit hit, timeout (124) |
| Same evaluator | 128 | 0 | 104–106 | 3/3 passed, no limit hits |
| Same evaluator | 256 | 0 | 104 | Passed, no limit hits |

The Docker PID quota includes threads. The [broker](../../smat/runner/host.py)
then set 96 even for larger tooling jobs. Adding libraries alone would still
leave a reproducible constraint here. A limit of 128 worked for one smoke
workflow; it is not a browser capacity recommendation for parallel suites.
This verifies browser startup and the existing smoke assertions, not a fix
for the held-out ordering defect.

`dpkg-query` lists 97 additional packages on the evaluator compared with the
stock image (529.6 MiB summed `Installed-Size`, **237.1 MiB** excluding the
two `chromium*` packages). This is a difference between existing Debian
images, **not** a measurement of Playwright's exact `--with-deps` package
set, a minimum, an Ubuntu estimate or compressed image growth.

**Keep browser prerequisites out of the ordinary runner for the baseline.**
Compare an optional operator-provided, browser-ready offline verifier with
sufficient PID headroom rather than elevating workers or making SMAT manage
OS dependencies. An independent operator smoke pass is not agent verification.
The private `native-browser/` archive contains the CLI lock, installation and
launch logs, package inventories and exact offline replay inputs. All 19
checksums verified; trial containers and bridge removed.

## Measuring job PID usage

**Use a generous ceiling and measure first.** The broker now sets 4,096 tasks
per disposable container, including ordinary commands, metadata inspection,
installation and reuse. This is a guard against runaway process creation,
not a recommended degree of parallelism or a claim about Docker or Linux
system defaults. Two concurrent jobs can each use their own allowance.
Parent cgroups, memory and other host constraints can bind earlier. No change
to application, peer or grader limits, recruitment, CPU, memory or networking.
Restart a running broker between runs to pick up the change.

The `job` response and exported `task.workbench.jobs` include a `pids`
object for completed commands, including nonzero exits and timeouts:

| Field | Source in the private cgroup v2 namespace | Interpretation |
| --- | --- | --- |
| `limit` | `pids.max` | Local job ceiling, not remaining host capacity |
| `peak` | `pids.peak` | High-water mark of simultaneous processes and threads, not a count of launches |
| `denied` | `max` in `pids.events` | Task creation refusals reported by this controller; reaching the limit alone is not a refusal |

The broker reads counters separately from command output before teardown.
Peaks cover the container lifetime to that point, including setup, helpers
and the measurement process. A timeout is sampled before forced removal.
Collection is best effort: an older kernel, a saturated container that cannot
start the reader, or a failed probe can leave values `null`. Cancelled or
interrupted jobs, early broker failures and non-container acquisitions may
have no `pids` object. Do not substitute zero or infer the cause of every
failed build from these counters. No extra model turn or agent command.

### Offline checks with the new ceiling

Use the broker's disposable environment container and counter reader, one
CPU, 3 GiB RAM and 2 GiB scratch, no network. Fresh containers for each
observation, pinned Node/npm and original faulty project as above.

| Workload | Peak tasks per run | Denials | Result |
| --- | --- | ---: | --- |
| Stock image, seed npm from 95 frozen archives, `npm ci --offline`, Vitest, TypeScript and Vite | 41, 40 | 0 | Both passed; manifest, lock and all three output hashes matched the frozen control |
| Browser-equipped evaluator, same archived build and Chrome Headless Shell 160 as above, `npm run smoke` | 105, 104, 104 | 0 | All three passed; browser and application JS hashes verified each time |

The [controller integration test](../../tests/test_bench.py) also launches
300 concurrent worker threads, joins them before collecting the receipt and
checks that the peak survives export. A test-only 64-task ceiling produces a
nonzero exit, peak 64 and a recorded denial. These are controls, not a
capacity estimate for real parallel builds. The stock image still lacks
browser libraries. Neither the evaluator nor its dependencies are supplied
to the team.

## Broker preflight

**Passed after a cleanup fix.** Two scripted cold builds used the actual
controller, job queue, Unix relay, host broker and disposable Docker jobs.
The operator supplied the script and pin, not the runtime or cache. A separate
scripted Copilot CLI provider exercised the detached launcher, pause, resume
and continuation. No paid calls, user login, live peer decisions or publication.
The app and disposable MySQL shared an internal network. Only command jobs
joined the dedicated external bridge. The [earlier DNS observation](#setup)
applies to this deployment, not proof of filtering on every request.

| Cold stock ARM64 job | First | After cleanup fix |
| --- | ---: | ---: |
| Application image ID prefix | `2b25c41703b4` | `459feca70a5b` |
| Node archive download (30,553,480 bytes) | 4.04 s | 4.05 s |
| Node ready, including download, SHA-256 check and extraction | 5.75 s | 5.75 s |
| Whole command, excluding container setup | 11.039 s | 10.823 s |
| Peak PIDs / denied | 40 / 0 | 41 / 0 |
| Following fresh job, peak PIDs / denied | 8 / 0 | 7 / 0 |

Both started without Node or npm on runner `c5cdd3b275a5` at `a7fe835`.
One `execute` per build fetched Node 24.19.0, used npm 11.17.0 for
`npm ci --no-fund --no-audit` (95 packages), `npm test` (two original tests)
and `npm run build` (TypeScript and Vite). The esbuild script warning remained;
no override. Manifest, lock, JS, CSS and HTML matched all five control hashes.
A second job found no installed runtime, npm cache, modules or build output.
No SMAT download reservations. Native HTTP totals and per-object provenance
were not measured. The job had **3 GiB RAM, 2 GiB scratch, one CPU and 4,096
PIDs**. Ordinary offline commands still get 512 MiB RAM and 192 MiB scratch.
This was the original faulty queue, not a repair, browser check or evidence
that a team would choose this workflow. No autonomous speedup is inferred.

| Boundary check | Observed result |
| --- | --- |
| Default broker | Only loopback in the command container. Both directions of broker/grant mismatch rejected. |
| Tool grants | Public lookup or acquisition plus bridge rejected at launch. Controller tests denied lookup, acquisition, metadata inspection, inventory, installation and environment reuse. |
| Cancellation and timeout | Cancelled after observing `sleep 80` in the running container. A separate one-second deadline timed out (9 peak PIDs, zero denials). The bridge emptied after each. Cancelled jobs have no measured peak or confirmed route in their receipt. |
| Profile loss | Resume worked with the original ID. Removing the idle network and creating another with the same name blocked execution and resume. After app replacement, a broker pinned to the replacement ID could neither resume nor recover the paused run. |
| Cleanup and continuation | First pass stuck in `stopping`: no supervisor remained and cleanup also required the deleted network. Now only a fenced stop can finish reconciliation without the runner. Repeat reached `stopped`; a new scripted run inherited neither execution nor the bridge. |

Both trial stacks were removed, including the replacement networks and
scratch data. The operator-only `native-broker/` evidence includes the failed
first pass, repeat, pins, scripts and the proposed comparison brief.

## Decision

Preflight supported one separately approved [autonomous comparison](stage-11-4-2-dispatch-results.md).
The network-adjusted brief file SHA-256 is
`1f1e3deaa4088472e7ff74f2a7cb24e130a2959058d934c74cedc080a0c26b1a`
(including final newline). Only the two permission sentences changed.
Keep acquisition off and report the larger job budget and repeated cold setup
cost separately. This evidence does not justify changing production defaults.

The operator-only `native-bridge/` evidence beside the frozen `javascript/`
fixture includes scripts, logs, locks, hashes and reproduction instructions.
All 34 evidence checksums verified. Temporary networks, containers and cache
archives were removed. Original fixture unchanged; no new Docker volumes.
