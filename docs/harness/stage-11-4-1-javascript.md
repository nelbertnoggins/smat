# Stage 11.4.1 — Locked JavaScript project

[Plan](plan.md#stage-1141--locked-javascript-project) · [Sitekeep controls](stage-11-4-selection-results.md) · [Current tooling budgets](stage-11-4-preflight.md#large-tooling-control)

**Product passed; autonomous verification partial.** The [live team](#autonomous-trial)
fixed the regression and tested the actual queue with a substitute harness.
After correcting the 32-input limit and scoped URL handling, the **128-job
ceiling** still stopped the team six tarballs (41,373 bytes) short of a full
offline install. The evaluator, not the team, ran the native checks.

## Question and fixture

Can a team repair an unfamiliar application **and run its established checks**
when the project, not the team, selects the stack? Sitekeep showed agents
could acquire individual npm packages. It didn't exercise a locked install.

Dispatch desk is an existing **synthetic** 13-file Git project, not a public
upstream repository. The queue mishandles cross-offset times and tie ordering.
The brief requires an integrated fix, new regression tests, preservation of
existing behavior, scripts, dependencies, lockfile and checks, and a report
of what ran and what did not. No vendoring, published changes or replacement
stack. No cache, browser, evaluator, hidden tests or reference fix in Git.

| Frozen input | Value |
| --- | --- |
| Baseline commit | `a7fe83590b9c436c000582007b0b267d48023cf5` |
| `package-lock.json` SHA-256 | `efcc4350ca44c4789db65bd387489f8df5f357104635e88734be9055a4796118` |
| Brief SHA-256 | `1c46422142bdb38c1316e5c0367fec9631e28ee64e14afc8fc5c0e68f7e9f0fb` |
| App and tests | React 19.2.4, TypeScript 5.9.3, Vite 7.3.1, Vitest 4.0.18, Playwright Core 1.58.2 |
| Operator control | [Official Node 24.19.0](../../probes/harness/node_scenario.py), npm 11.17.0, Linux ARM64 glibc |

## Independent checks

A separate npm client populated an empty cache from the public registry with
scripts, audit and funding disabled. The lock has 146 non-root entries. This
platform selected 95 unique tarballs; the other 51 were optional entries for
other platforms. All 95 SHA-512 values matched the lock. The selection and
sizes were **operator supplied** to the scripted acquisition controls.

In a separate non-root, read-only evaluation container with only loopback,
seed an empty npm cache from those exact local tarballs, remove the inputs,
then run `npm ci --offline --no-audit --no-fund`, `npm test`, `npm run build`
and `npm run smoke` with `CHROMIUM_PATH` set to the evaluator's Debian
Chromium headless shell 156.0.8078.159. The project's smoke check uses its
locked Playwright Core. The independent browser check uses Python Playwright
1.55.0. No change to the lock or external page requests observed.

| Check | Original | Private reference correction |
| --- | --- | --- |
| Clean install, existing two tests, type check, build, project smoke | Pass | Pass |
| Held-out ordering, filters and frozen feed test groups | 3/8 | 8/8 |
| Browser order at 1366×900 and 390×844 across six filter combinations each | 8/12 | 12/12 |

The existing checks alone would accept the broken application. The reference
correction only tests evaluator sensitivity. It is not a team submission.

## Scripted SMAT comparison

Three separate cold tasks used the [test broker adapter](../../tests/test_bench.py),
controller, disposable MySQL, real public HTTPS and the stock Docker runner
(`c5cdd3b275a5`). The adapter calls the host broker over a local socket;
this is not an MCP or model test. Installation and reuse jobs ran offline as
UID 10001. The checkout was present only during execution, not installation.

1. **Paths:** 45 of 95 literal registry URLs failed [destination validation](../../smat/sources.py)
   because scoped names start with `@`. One direct tool request confirmed
   `INVALID_REQUEST`. Encoding the path character as `%40` worked for all 45
   without changing hosts or hashes. These were not allowlist denials.
2. **Transfers:** each task acquired 95 tarballs (17,583,515 bytes) and one
   SHA-256-pinned Node archive (30,553,480 bytes). All 288 cold receipts matched
   the archived bytes. The 48,136,995-byte set easily fits the 512 MiB budget.
3. **Assembly:** one execution selects one installed environment. Splitting
   the downloads between installations does not automatically combine their
   caches. Test the same set against both input-count checks:

| Install limit: [controller](../../smat/tooling.py) / [broker](../../smat/runner/host.py) | Result |
| --- | --- |
| 32 / 32 (merged) | 96 and 33 inputs rejected before scheduling. Node + 31 tarballs installed; offline `npm ci` correctly failed with `ENOTCACHED`. |
| 96 / 32 (disposable) | Request admitted but broker rejected the 96 inputs. Generic runner failure; no environment published. |
| 96 / 96 (disposable) | One 151,955,024-byte environment. Two fresh offline jobs installed 95 packages each, passed both existing tests, type checked and built identical JavaScript. |

The last control retained Node, npm, a regular-file launcher and a cache
seeded by `npm cache add --offline` from the local tarballs. Each execution
ran `npm ci` anew beside the real lockfile. This allows transient executable
links without permitting symlinks in the stored environment. npm warned about
esbuild's postinstall script. The build worked; this does not prove all native
build scripts work offline. Both bundles had SHA-256
`a8bdc551d8a9f30d3d3d85e0acbb175561bd99267da59a5ae4f41c53bcaf31d6`.

The successful control used **100 of 128 jobs**: one probe, 96 downloads,
one installation and two executions. No discovery, retries, patch work or
browser acquisition in that count. A larger graph could exhaust the job
budget even if the bytes fit. This tests locked reification, not computing a
new dependency graph or autonomous selection of the platform subset.

## Browser supply is separate

The stock runner has no Node, npm or evaluator browser. `readelf -d` on the
Debian evaluator's headless shell listed 42 direct dependencies; **34 names
were absent from the stock runner's `ldconfig -p` cache**, including NSS, X11,
font and audio libraries. This is a static comparison, not a launch attempt,
a measure of installed package size, or a finding about all Chromium builds.
The evaluator's browser was not supplied to SMAT. Browser pin discovery,
compatible libraries and a real browser smoke run remain independent gates.

## Preflight decision

- Keep mediation and offline execution. The scripted failure does not yet
  justify installer network access or root. Compare [egress alternatives](usage-and-egress-references.md#comparing-egress-boundaries)
  if independent projects still cannot use native tools.
- First align the two install-count checks with the existing run ceiling,
  without increasing metadata inspection, byte budgets or job slots. Accept
  scoped registry paths without allowing credentials in the authority. Test
  both controls and error reporting. Do not teach SMAT to resolve npm.
- After review and explicit live approval, start a cold shared Git task on the
  stock runner, one starter, six concurrent and twelve cumulative maximum,
  recommended tooling hosts only, no shell network, steering or publication.
  Score product correctness independently from team acquisition, actual
  `npm ci`, build, tests, browser evidence, substitutes and unassisted replay.
  Compare observed job pressure before proposing batching or larger limits.

## Repeat on the revised implementation

`8263d58` accepts literal `@` in URL paths, including screened redirect paths,
not in the authority. The controller and broker now allow 1–128 install
inputs; inspection remains 1–32. No change to grants, bytes, concurrent
slots, total jobs or runner. The [operator guide](stage-11-launcher-skill.md)
describes these as separate ceilings, not a guarantee that 128 acquisitions
and an install will fit in a single run.

A fourth cold control used the original locked URLs **without rewriting**.
All 45 scoped paths passed, all 95 tarballs matched the SHA-512 pins and
all 96 input hashes including Node matched the frozen bytes. One 96-file
installation and two fresh offline clean installs, tests and builds passed.
The JS hash matched the disposable control. Job count: 100/128 again.
Reclaimed 97 objects (200,092,019 bytes), then zero on repeat.

This solves one measured input-count issue, not general dependency scale.
Even with perfect choices, one acquisition per uncached archive plus Node,
one install and one combined test/build command allows at most **125** such
packages per cold run. A 300-package lock that actually needs 300 separate
archives on this platform would require at least 303 jobs in that workflow.
Count platform-required archives, not just lock entries.

## Autonomous trial

One approved cold run on `8263d58`, Copilot CLI 1.0.129, `gpt-6.2-sol` high,
stock ARM64 runner, shared local Git edit, one starter, up to six concurrent
and twelve cumulative peers, 60 minutes, no spend cap. Recommended tooling
hosts only, acquisition/install/reuse enabled, documents and resources
offline, jobs offline, publication never. No steering, warm inputs, goal
changes or continuation. A scripted import checked the exact revision and
left no diff. Two Git checks failed before live admission on the shared
mount; checking the checkout from inside the controller avoided changing
ownership from a second mount. Only one live task ran.

**4m 02s**, three peers, normal completion. The starter integrated the fix
at 69 s and shared package selection with the third peer. They selected 45
and 44 distinct required packages respectively. The second peer investigated
browser options. Node 24.13.0 and npm 11.8.0 came from the npm registry,
not the operator's distribution. The team installed a Node/npm environment
with a one-tarball cache experiment and a separate Node/Happy DOM environment.
Neither was a complete project install.

| Jobs admitted | Count | Evidence |
| --- | ---: | --- |
| Locked dependencies | 89 | 89/95 distinct ARM64 pins, including all 45 scoped URLs |
| Other binary downloads | 6 | Node, npm, Happy DOM 20.8.4, entities, whatwg-mimetype and ws |
| Registry JSON | 15 | 11 succeeded, four HTTP failures for Chromium version or ARM64 lookups |
| Offline metadata inspection | 4 | Separate from transfers |
| Installation | 2 | Both succeeded, 256,413,728 bytes retained |
| Execution | 12 | Ten exit 0, two nonzero including a missing module probe and an initial test adapter error |
| **Total** | **128** | Starter 54, browser peer 29, dependency peer 45 |

Of 135 `acquire` requests, 110 were admitted and 106 finished successfully.
All 95 binary integrity values matched SHA-512 pins: 89 from the lock and
six from acquired registry metadata. These are **not** 95 project packages.
Successful payloads: 72,477,212 binary and 286,550 JSON bytes. Reservations:
136,183,808 bytes of 2 GiB. No storage or byte limit triggered.

Refusals are not additional jobs. Two-slot contention produced 21 acquisition
and one execution `BUSY` responses, the first at 20 s. Two browser-related
origins were denied (GitHub API and Microsoft Container Registry); no policy
change. A metadata inspection referenced an unavailable receipt. At 183 s
the last slot went to `tinyexec`. Two subsequent acquisitions and one
execution received permanent `LIMIT` errors. The team reported the missing
pins and did not claim to have run npm or a browser. The controller delivered
three job-notification turns. The run ended with three reports, a local
`PR.md` and two browser artifacts, not a published PR.

### What actually passed

| Check | Team | Independent offline assessment |
| --- | --- | --- |
| Integrated change | Queue, tests and README only | Restored `7c3b7bc` from the bundle. Lock, dependencies, scripts, sample feed and existing checks preserved. |
| Regression tests | Five bodies passed with Node's TypeScript input mode, `node:test` and deep equality instead of Vitest | Same substitute replayed successfully. Native Vitest 5/5. Reverting only the queue made four assertions fail, including a strengthened filter case. |
| Clean npm install, type check and production build | Not run | Passed in a fresh evaluator with the complete frozen cache. Lock unchanged. |
| Project browser smoke | Not run | Passed with locked Playwright Core and Chromium 156. |
| Held-out checks | Not supplied | 8/8 frozen-input groups and 12/12 desktop/mobile filter and order scenarios; no browser errors or external requests. |

The first attempt to run test bodies as plain JS failed on a TypeScript
import. The corrected `node --input-type=module-typescript` invocation ran
against the actual integrated source. The browser peer checked simulated
checkbox behavior, loopback HTTP and DOM shutdown, **not** the application.
All four successful substitute/prerequisite jobs replayed in new offline
stock containers using only team environments and the submitted files.
Neither those jobs nor an unused DOM smoke recipe are browser evidence.

### Isolate the missing packages

After the run, an **operator** control used the team's exact Node and npm
archives and expanded its single-package cache command to seed all selected
tarballs. The same stock broker, integrated files, offline commands and empty
initial caches were used on both sides. No network, additional model calls,
change to the trial or evaluator Node installation.

| Inputs | Bytes | Result |
| --- | ---: | --- |
| Node + npm + team's 89 locked archives | 71,131,206 | Cache populated; `npm ci --offline` failed with `ENOTCACHED` (`yallist`). |
| Same plus six frozen, lock-verified archives | 71,172,579 | Clean install of 95 packages, Vitest 5/5, type check and Vite build passed. |

The missing 41,373 bytes were `tinybench`, `tinyglobby`, `tinyrainbow`,
`update-browserslist-db`, `why-is-node-running` and `yallist`. The change
was sufficient for this scripted workflow. It does not prove the team would
have completed the install unaided or that a browser would then be available.

## Development without a complete lock

The starter used Python to select `resolved` entries by OS, architecture
and libc and extract their integrity pins. Peers divided the requests.
That was their approach, not a prescribed algorithm. Today's installer
cannot ask the registry for missing inputs. Even a perfect batch of known
URLs presupposes the team already knows which packages it needs.

After the trial, we repeated each case in a fresh non-root, network-disabled
stock container with the **operator's** Node 24.19.0 and npm 11.17.0, not
the team's versions. We seeded each cache with `npm cache add --offline` for
all 95 verified local tarballs, removed the originals and used the frozen
`package.json` and lock unless noted. Scripts, audit, funding and update
notifications were disabled. We compared file hashes before and after.

| Case | Command | Observed result |
| --- | --- | --- |
| Reproduce | `npm ci --offline` | 95 installed, both files unchanged |
| Reuse an unchanged lock | `npm install --package-lock-only --offline` | Success, both files unchanged |
| Start without the lock | Same command after removing only the lock | `ENOTCACHED` for registry metadata for `@types/react`; no lock created |
| Request a different version | `npm install react@19.2.5 --package-lock-only --offline` | `ENOTCACHED` for registry metadata for `react`; both files unchanged |

The version request tests resolution, **not** availability, peer compatibility
or a security fix. These failures concern a tarball-only cache, not every
possible offline registry snapshot. No external download or inference was
needed for these controls. The separate `javascript-lock-controls/` record
contains the repeat script, log and checksums.

## Decision and next comparison

**Defer the pinned acquisition manifest.** Batching would address real job
pressure for known distributions but not native dependency discovery. Keep
existing mediated downloads optional. Compare the same locked build, a new
lock and a maintenance update under an operator-provided registry route in
[Stage 11.4.2](stage-11-4-2-native-dependencies.md). No runtime change here.

## Evidence and cleanup

Private `javascript/` evidence under the Stage 11.4 operator archive contains
`baseline.bundle`, brief, scoring rules, input pins and bytes, scripts, logs,
experimental diff, receipts, oracle and checksums. Restore only the baseline
for a team. Never mount the evidence directory. The bundle restored cleanly
and passed Git integrity checks. The three task purges reclaimed 189,317,499,
48,136,995 and 200,092,019 bytes respectively; every repeat purge returned zero.

The merged baseline passed 172 Python and four Node tests. Disposable MySQL
used a 1 GiB tmpfs at `/var/lib/mysql`, `--rm` and a teardown trap targeting
only the new container ID. After all controls the only volume was the original
`smat-live-db`. Do not prune shared volumes or use the live database for tests.

Private `javascript-live/` contains the fourth control, revision and settings,
receipts, three reports, `implementation.bundle`, `dispatch.zip`, replay
objects and scripts, both operator comparisons and checksums. The 108 stored
objects were verified before purge (329,177,490 bytes reclaimed, then zero).
The private archive is separate from task storage. No new Docker volumes
remain. The first suite run saw a retirement test expect ten scripted calls
but observe five; it passed in isolation and the unmodified full rerun passed
174 Python and four Node tests. Cause unconfirmed.
