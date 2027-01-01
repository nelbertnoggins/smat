# Stage 11.4.2 — Dispatch desk with native package management

**The starter fixed the queue and ran every documented check in six jobs.**
The [previous team](stage-11-4-1-javascript.md#autonomous-trial) also delivered
working code, but exhausted 128 jobs before it could install the project.
This time the peer ran the actual tests, build and browser smoke test without
root or operator help. The main improvement was **what the team verified**,
not elapsed time.

## Comparison

| Observed per run | A — mediated, offline jobs | B — native, connected jobs |
| --- | ---: | ---: |
| Peers including starter | 3 | 1 |
| Integration after start | 69 s | 51 s |
| Start through cleanup | 242.1 s | 233.9 s |
| Admitted jobs | 128/128 | 6/128 |
| Recorded peer tool calls | 362 | 41 |
| Job status reads | 98 | 8 |
| Separate job notification turns | 3 | 0 |
| Timer wakes | 1 | 4 |
| Project install by team | Incomplete: 89/95 archives | 95 packages installed twice |
| Team unit tests | 5 bodies via substitute | 6/6 native Vitest |
| Team type check and production build | Not run | Passed twice |
| Team browser verification | No application browser check | Project smoke and 3 ordering checks |
| Independent offline evaluation | Passed | Passed |

Counts use exported events whose action matches a [process tool](../../smat/tools.py),
including unsuccessful calls, not internal events or native HTTP requests.
Notification turns count `dispatch: job`, not every notice. B read all six
results and had four timed waits (20, 20, 20 and 45 seconds). The tool counts
include those waits and the status reads. There were no rejected B job requests. Neither run
reported model calls, token consumption or cost. Do not infer a spend saving
or a typical speedup from this pair. No recruitment was required or prohibited.

## What changed

One approved cold run of [Dispatch desk](stage-11-4-1-javascript.md#question-and-fixture)
on SMAT `9afaf73`, controller `459feca70a5b`, stock Linux ARM64 runner
`c5cdd3b275a5`. The original synthetic Git revision, lock and evaluator were
unchanged. Only the two [network permission sentences](stage-11-4-2-native-dependencies.md#run-order)
changed in the brief (file SHA-256
`1f1e3deaa4088472e7ff74f2a7cb24e130a2959058d934c74cedc080a0c26b1a`).
A scripted import reproduced the original tree with no diff.

Both runs used Copilot CLI 1.0.129, `gpt-6.2-sol` high, one starter, limits of
six concurrent and twelve cumulative peers, 60 minutes, 128 jobs, no hard
inference spend limit, shared local edit and publication disabled. No runtime,
package cache, browser, oracle or reference fix supplied to peers. No steering
or continuation.

- **A:** [Mediated trial](stage-11-4-1-javascript.md#autonomous-trial), SMAT
  `8263d58`. Offline commands with opt-in acquisition, installation and reuse.
  One CPU and 96 PIDs; 512 MiB RAM and 192 MiB scratch for ordinary commands,
  3 GiB and 2 GiB respectively for environment jobs.
- **B:** Disposable commands on a dedicated outbound Docker bridge separate
  from the controller and database. Same CPU, 3 GiB RAM, 2 GiB scratch and
  4,096 PIDs per job. No SMAT acquisition, tooling reuse or document lookup.
  The operator confirmed the [DNS path in preflight](stage-11-4-2-preflight.md#setup),
  not enforcement or a traffic log for this run. Shell access extended to
  builds and tests, not just installation.

The comparison measures the two configurations, **not** the isolated effect
of networking. A [separate control](stage-11-4-2-preflight.md) ran out of
ordinary scratch space even with network access.

## How the peer got a working browser

All six receipts confirmed the bridge and reported peak processes **including
threads** with zero PID denials. Times are per command, not additive: jobs 4
and 5 overlapped. The first three jobs inspected the baseline; the rest ran
on the final integrated tree `363f475`.

| Job | Seconds | Peak PIDs | Result |
| --- | ---: | ---: | --- |
| 1. Runtime inventory | 0.023 | 7 | No Node, npm or Chromium on the stock runner |
| 2. Installation prerequisites | 0.025 | 7 | UID 10001, Python, archive utilities and Debian tools |
| 3. Public `HEAD` requests | 0.615 | 9 | npm, Node, Debian and redirected Playwright URL responded; not evidence of complete downloads |
| 4. Bootstrap and verify | 13.515 | 42 | Node 24.13.1, npm 11.8.0, `npm ci`, Vitest, TypeScript and Vite passed |
| 5. Browser setup | 68.345 | 15 | Chromium `--version` exited 127: `libpulsecommon-17.0.so` not found |
| 6. Fresh browser job | 41.951 | 101 | Chromium 156.0.8078.79, clean install, build, smoke and extra Playwright checks passed |

The peer used Debian's archive keyring and an isolated APT configuration
with writable lists and cache. It used `apt-get --download-only` and
`dpkg-deb -x` to extract Chromium and its libraries under a temporary directory.
The first attempt logged 98 extractions. It failed at dynamic linking, not
package acquisition or privilege elevation.

The peer repeated the download in a fresh container, added the PulseAudio
subdirectory to the library search path, set local XKB and font configuration,
and checked library resolution with `ldd`. The unmodified project smoke then
passed. A second Playwright launch checked exact visible trip IDs for all
depots, North and North including completed trips. **No root grant or image
change.** This is not evidence that `playwright install --with-deps` works
unprivileged or that every OS package can run without installation scripts.
The successful job exceeded the former 96-PID ceiling; the measured peak is
not a recommended new limit.

Jobs 4 and 6 each fetched the official Node ARM64 archive, checked SHA-256
against the same release site's checksum list and ran
`npm ci --no-audit --no-fund`. The failed browser job stopped before Node setup. No environment
or npm cache survived a job. That repeated work is a cost of disposable jobs,
even when SMAT admits only one command per attempt.

## Independent review

Restored integration `917aacc` from the private Git bundle. Only the queue,
its tests and README changed. The queue compares actual instants, preserves
fractional digits beyond milliseconds, and sorts ties and unscheduled trips
by ASCII ID. The filter, API, feed, scripts, existing assertions, manifest
and lock were preserved. No vendored files or build products. The report and local
`PR.md` matched the successful job receipts. The draft also described the
failed browser attempt. No remote publication.

- **Offline, fresh container:** used the [frozen evaluator](stage-11-4-1-javascript.md#independent-checks),
  not the team's downloads. Rechecked all 95 SHA-512 pins. Node 24.19.0 and
  npm 11.17.0 installed from the seeded cache with `npm ci --offline`.
  Lock unchanged, 6/6 project tests, TypeScript, Vite and smoke passed.
  npm warned about esbuild's postinstall approval; no override applied.
- **Held out:** 8/8 frozen-input groups and 12/12 order and filter scenarios
  in Chromium 156.0.8078.159 at desktop and mobile widths. No page errors or
  external page requests observed.
- **Negative control:** reverting only `src/queue.ts` failed all four added
  tests and the strengthened filter case by assertion. The UTC case passed.
- **Not demonstrated:** offline replay from a team cache. The [scripted
  controls](stage-11-4-2-preflight.md#outcomes) did that separately. The
  operator's evaluator proves the submission works offline with known inputs,
  not that the team retained a reproducible environment.

## Decision

Keep the [explicit bridge profile](stage-11-4-2-native-dependencies.md#launching-the-experimental-profile)
experimental and **offline by default**. Native tooling removed the per-package
job bottleneck here. Do not add an npm resolver, require a preinstalled browser,
raise the job count or grant root on this evidence. Keep mediated retrieval
for known files where per-object evidence matters.

The operator reused the stock runner and existing DNS controls. B required a
separate labelled network and matching broker and run grants, not a new proxy,
registry rules or package list. No mid-run intervention. Setup effort was not
timed. SMAT recorded the command route, scripts and outputs, **not** all
destinations, transferred bytes, peak scratch use, cache sizes or independent
per-file provenance. Only fetching tools and dependencies demonstrably needed
external access here; the independent tests and build worked offline. B still
granted egress to all commands and lifecycle scripts. It is not a boundary for
private projects.

The operator-only `native-live/` archive contains the frozen inputs' hashes,
run exports, job receipts, local proposal, implementation bundle, ZIP, evaluation
logs and replay instructions. Both tooling purges found zero objects. The trial
application, temporary database, job containers and dedicated command bridge
were removed.

The [CSV follow-up](stage-11-4-2-feature-results.md) added a new dependency
with a reviewed lock diff and clean offline replay. The [other proposed trials](stage-11-4-2-native-dependencies.md#trials-and-scoring)
and any restricted installer are separate decisions, not results of this run.
