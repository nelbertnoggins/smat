# Stage 11.4.2 — Native npm bridge preflight

[Trial design](stage-11-4-2-native-dependencies.md#approved-baseline-external-docker-bridge) · [Mediated comparison](stage-11-4-1-javascript.md#development-without-a-complete-lock)

**Three scripted workflows passed on an external Docker bridge and replayed
without a network.** These are operator commands in disposable containers,
not SMAT team results. No inference, application deployment, connected broker,
production image change or new SMAT grant. The separate budget control failed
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

## Decision

Proceed to a **trial-only, operator-selected broker profile**. Use the existing
larger environment-job budget for the comparison, not a global increase to
ordinary offline jobs. Report that difference, and cold setup cost on each
fresh job. A connected job must never be presented as offline. Keep the
mediated acquisition tools off. Verify profile identity, cancellation,
cleanup, recovery and fresh continuation with a scripted provider before
[requesting a separate autonomous run](stage-11-4-2-native-dependencies.md#run-order).
This evidence does not justify building a proxy or changing production defaults.

The operator-only `native-bridge/` evidence beside the frozen `javascript/`
fixture includes scripts, logs, locks, hashes and reproduction instructions.
All 34 evidence checksums verified. Temporary networks, containers and cache
archives were removed. Original fixture unchanged; no new Docker volumes.
