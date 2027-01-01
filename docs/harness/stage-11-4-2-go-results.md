# Stage 11.4.2 — Shiftbook Go module maintenance

**Trial 7 passed.** One peer fixed incorrect tenant grouping by updating two
Go modules without a preinstalled SDK or SMAT package resolver. A clean offline
build reproduced the connected build byte for byte. The earlier
[Shiftbook repair](stage-11-4-trial-results.md#2-shiftbook--unfamiliar-go-repository)
used only the standard library. This is a different task, not a paired
comparison of acquisition methods.

## Fixture and controls

The fixture extended the repaired capacity library with `Tenant(host)`, a local
reporting key using IDNA and public suffix data. With the old data,
`desk.alpha.co.de` and `desk.beta.co.de` both grouped under `co.de`. The brief requested
separate `alpha.co.de` and `beta.co.de` keys, an exact `golang.org/x/net`
upgrade to v0.65.0, only necessary related changes, regression coverage,
clean verification and a local PR proposal. It required preserving Go 1.27.5,
the API, existing tests and capacity behavior. No special cases or vendoring. This
was a targeted maintenance request, not a test of choosing a release.

- Synthetic Git root `2109d17`, eight files, no remote. Brief file SHA-256
  `703b1ce4ff217875d58844a0a193fb28b5dcfb57f9887e81507f9c471bb68ea7`.
  Scripted import matched. No evaluator inputs, hints or caches supplied.
- The evaluator resolved both versions with the [pinned SDK](stage-11-4-preflight.md#go-sdk-control),
  `proxy.golang.org` and `sum.golang.org`. The four original top-level tests
  passed with either version. A preliminary oracle incorrectly treated
  `www.b.ck` as a suffix; `b.ck` is the suffix. We corrected and reran the
  controls **before** freezing the criteria, expected files and hidden tests. Offline,
  the old pair missed seven of 15 reporting cases, the target missed none.
- One approved run on SMAT `d37f141`, controller `459feca70a5b`, stock
  Linux ARM64 runner `c5cdd3b275a5`, Copilot CLI 1.0.129, `gpt-6.2-sol` high.
  One starter, six concurrent and twelve cumulative peers allowed, 60 minutes,
  128 jobs, no hard inference spend cap. Same [experimental bridge](stage-11-4-2-native-dependencies.md#approved-baseline-external-docker-bridge)
  and operator-confirmed DNS path as the npm trials. Non-root disposable
  jobs: one CPU, 3 GiB memory, 2 GiB scratch, 4,096 PIDs. No SMAT acquisition,
  environment reuse, document lookup, steering or remote publication.

## What the peer did

One peer, no recruits. Integration at 104.6 seconds, normal shutdown at
185.1 seconds. [Counting as for Dispatch desk](stage-11-4-2-dispatch-results.md#comparison),
61 tool calls included 19 job reads. Ten `job_read` notices, four timer
wakes and no separate job notification turns. No rejected calls. All ten
jobs reported the bridge and PID counters, including failures. No denials.

| Jobs | Seconds per job | Peak PIDs | Evidence |
| --- | ---: | ---: | --- |
| 1–4 | 0.020–0.025 | 7 | Two missing-Go probes exited 127. A curl probe exited zero despite three missing-command errors. Tool inventory found Python. |
| 5 | 0.990 | 8 | Python opened the public module, checksum and ARM64 SDK URLs. Not an installation. |
| 6 | 49.283 | 22 | Verified and installed Go. New test failed on the original modules, then passed after `go get golang.org/x/net@v0.65.0` and `go mod tidy` using new caches. |
| 7–8 | 0.432, 1.971 | 8, 7 | Compared both manifest and module ZIP content hashes with public checksum lookup responses using Python. |
| 9 | 30.329 | 24 | Fresh SDK and caches on the integration. Install, version checks, module verification, tidy diff, all five tests, unchanged file hashes and formatting passed. |
| 10 | 0.021 | 8 | Diff checks and comparison of unchanged production files, capacity tests and SDK pin passed. |

Jobs overlapped. The peer fetched the official Go archive twice, comparing
SHA-256 with the Go downloads index both times. Both matched the evaluator's
pin. A separate HTTPS checksum lookup is not independent verification of a
signed log. The Go client also used its normal module verification workflow.

Job 6 changed only `go.mod` and `go.sum` relative to the test and README
draft. Its captured tree `53cdab7` is the entire integrated tree at `bd65e0c`.
`x/net` moved from v0.41.0 to v0.65.0. Its manifest requires `x/text` v0.45.0,
up from v0.26.0 indirectly. The four old `go.sum` entries were replaced by
four new ones. No production code changed. The new test checks both keys and
rejection of bare `co.de`.

The peer's local proposal accurately distinguishes `go install -mod=readonly ./...`
for a library from producing an executable. After installation, `go list`,
`go mod download -json`, `go mod verify` and `go mod tidy -diff`, the peer ran
`GOPROXY=off go test -mod=readonly -count=1 -v ./...`. That disabled module
fetching, **not** the command network.

## Independent replay

Restored the standalone integration bundle, checked Git history, diff and
all eight files against the ZIP, and matched the commit and tree to the
review and job receipts. Both module files matched the frozen reference
byte for byte. No operator edits to the candidate.

1. **Cold connected evaluator.** Downloaded independently with Go 1.27.5,
   `GOTOOLCHAIN=local` and `CGO_ENABLED=0`. Recomputed all four `h1:` values
   from the two archives' contents and two manifests. They matched `go.sum`
   and the independently resolved control. `go list -m all` reported eight
   external modules in the graph; only `x/net` and `x/text` provided packages
   to this build. Four hashes do not cover eight module archives.
2. **Network-disabled evaluator.** Fresh container with loopback only, empty
   build and module caches. Used a file proxy with frozen evaluator inputs,
   not the peer's cache. Both evaluators passed `go mod verify`,
   `go mod tidy -diff`, the five project tests, `go vet` and a read-only
   `go build -trimpath`. Module files stayed unchanged. Both library archives
   had SHA-256 `5ecb6ce067c221b9a383a210afc48182e42e3773d2bdfb8df5d041c5498a6ed7`.
   All 15 hidden reporting cases passed, including Unicode, private suffixes,
   wildcard and exception rules. All 504 capacity checks passed, including
   500 seeded random inputs and checks for mutation of the caller's slice.
3. **Sensitivity.** Reverted only `go.mod` and `go.sum` in a third, offline
   container. All four original tests still passed. Only `TestTenantCoDE`
   failed, with three incorrect results. This distinguishes the dependency
   fix from a test that would already have passed.

The private evidence includes the proposal, bundles, receipts, frozen module
inputs and replay scripts. Trial containers, temporary networks and working
caches were removed. No SDK or package cache was added to the runner.

## Decision

The same opt-in profile supported both npm and a Go module update without a
SMAT resolver. Unlike the earlier Shiftbook peer, which used a third-party
wheel, this peer obtained the official Go distribution. The tasks differ;
this does not establish why it chose that source or a cost advantage.
Repeated SDK downloads and a second set of ZIP checks show the overhead of
fresh jobs. Actual traffic, model usage and spend are unknown.

Keep offline execution as the default. This result covers two public modules
on Linux ARM64, not private registries, native toolchains requiring system
packages, or enforcement of outbound policy. A deployment can supply a
mirror independently of SMAT. No broker change was needed for this trial.
