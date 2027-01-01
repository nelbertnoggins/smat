# Stage 11.4.1 — Locked JavaScript project

[Plan](plan.md#stage-1141--locked-javascript-project) · [Sitekeep controls](stage-11-4-selection-results.md) · [Current tooling budgets](stage-11-4-preflight.md#large-tooling-control)

**Scripted preflight only.** At `a193947` a small React project exceeded
SMAT's **installation input count**, not its download or storage budgets.
With that count increased in a disposable copy, native `npm ci` worked twice
offline. The production code, runner and permissions are unchanged. No live
trial or inference yet.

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

## Decision before live work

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
