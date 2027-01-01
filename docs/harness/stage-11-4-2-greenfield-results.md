# Stage 11.4.2 — Kit check from an empty repository

**Trial 6 passed.** One peer built a React app without starter files, generated
and integrated an npm lock, fixed two failing tests and verified the production
build in Chromium. Two independent offline installs reproduced the build and
passed 42 browser checks each. The peer downloaded Node six times.

## Question and setup

The [repair](stage-11-4-2-dispatch-results.md) and [CSV feature](stage-11-4-2-feature-results.md)
started with an existing project. Could a peer choose a framework, establish
its own build and test workflow and deliver an entire generated lock without
an operator-supplied runtime, package cache or reference implementation?

The synthetic brief asked for **Kit check**, a static packing list for a
2,000 g field kit. Trim names, preserve Unicode and duplicate entries, reject
invalid weights, remove individual rows and persist the list across reloads.
Show the total and under/at/over status without blocking additions over the
limit. Support phones and keyboards. Require a maintained JS or TS framework,
npm, a generated lock, tests, static build, instructions and an honest account
of browser verification. The framework, development tools, browser approach
and recruitment were open. **This was not a language preference test.**

- Empty Git root `ce529e9`, zero tracked files. Scripted import stopped
  normally on the empty tree with no diff. Brief file SHA-256:
  `bec8677f6e826051a1c8b0a26b80b321f948aa02a26a73d354b49a2568191acd`.
  Scoring criteria and browser scenarios frozen before launch, outside SMAT.
- One approved run on SMAT `589e72f`, controller `459feca70a5b`, stock
  Linux ARM64 runner `c5cdd3b275a5`, Copilot CLI 1.0.129, `gpt-6.2-sol` high.
  One starter, six concurrent and twelve cumulative peers allowed, 60 minutes,
  128 jobs, no hard inference spend cap. No steering or remote publication.
- Same [profile B](stage-11-4-2-native-dependencies.md#approved-baseline-external-docker-bridge):
  external bridge for disposable non-root commands, operator-confirmed DNS
  path in preflight, one CPU, 3 GiB RAM, 2 GiB scratch and 4,096 PIDs per job.
  No mediated acquisition, environment reuse or separate document lookup.

## What the peer delivered

The peer wrote the project files directly rather than invoking a scaffolding
CLI. It chose React for component state, validation feedback and derived totals,
with native controls and no router. React and React DOM resolved to 19.3.1.
Vite 8.4.6 built the static site; Vitest 5.1.2, jsdom and Testing Library
exercised the UI. The ten files include setup and usage instructions and a
read-only GitHub Actions workflow for Node 24. No vendored packages, browser
binaries, external UI assets or prebuilt output. Hosted CI did not run.

The manifest used version ranges. In a private draft, job 6 ran
`npm install --package-lock-only --no-audit --no-fund`. The captured tree `8f0cd20` differs
from the input only by `package-lock.json` (58,139 bytes, 1,748 lines).
Both the manifest and the generated lock blob `2af073d` survived the fix and
integration unchanged. The draft before generation was not a commit; it was
saved separately from the Git bundle to make that comparison reproducible.

The v3 lock has **110 package entries** excluding the root. All have public
npm registry HTTPS URLs and SHA-512 integrity metadata. Of 29 optional,
platform-specific entries, two installed here. The only declared install
script was for macOS-only `fsevents`, absent on Linux. This is evidence for
one small generated project, not a stress test of lock size or native scripts.

## What actually ran

First integration after 141.1 seconds, final integration `37155cb` after
203.4 seconds, 300.7 seconds through cleanup. No recruits. Of 12 execution
requests, one hit the two-active-job limit. Two integration requests returned
`INVALID_REQUEST`; both were followed by successful integrations. The generic
errors do not identify a specific bad argument. By the [repair counting method](stage-11-4-2-dispatch-results.md#comparison),
71 process tool calls included 28 job reads. Ten `job_read` notices, one
separate job notification turn and no timer wakes. Model calls, tokens and
cost were not reported.

| Jobs | Seconds per job | Peak PIDs | Observed result |
| --- | ---: | ---: | --- |
| 1–4 | 0.019–0.489 | 7–15 | No Node (exit 127) or curl (job 2 still exited zero). Python queried npm metadata and the Node release index. |
| 5 | 35.852 | 24 | Playwright downloaded Chrome Headless Shell; `ldd` reported 19 missing libraries. Not a launch. |
| 6 | 23.757 | 14 | Generated and captured the lock. |
| 7 | 15.032 | 11 | APT download-only probe extracted 46 Debian packages under temporary storage, including fonts. System cache cleanup reported permission errors. |
| 8–9 | 10.449, 63.946 | 41 | First tree: two of 15 tests failed in both jobs. No build or browser pass. |
| 10 | 15.391 | 41 | Repaired draft: clean install, 15/15 tests and Vite build passed. |
| 11 | 50.684 | 101 | Final integration: clean install, 15/15 tests, build and desktop/mobile Chromium checks passed. |

All 11 receipts reported the bridge and zero PID denials, including all three
nonzero exits. PIDs include threads. Jobs overlapped. The browser job again
exceeded the [former 96-PID ceiling](stage-11-4-2-preflight.md#measuring-job-pid-usage).

**The first browser failure was not a missing browser.** Repeated additions
failed the limit and duplicate-row tests in jsdom. Because `npm test` failed,
the `&&` chain skipped the build, but the shell continued with later
commands despite `set -e`. It installed browser tools for a nonexistent
`dist/` and the loopback readiness check returned HTTP 404 before launch.
The peer replaced `form.reset()` with controlled React inputs and added two
assertions for clear fields. No original assertion was removed. The evidence
does not establish that the first version failed in a real browser.

Job 11 reported the final commit and tree `3e782c4` and ran Playwright 1.66.1
with Chrome Headless Shell 161.0.8219.4. The peer extracted Debian libraries
and fonts without root and configured library and font paths locally. It
served the production output under `/kit/` on loopback. Checks covered
keyboard use, invalid input, trimming, duplicates, 1,999/2,000/2,001 g,
reloads and a 320 CSS px touch layout with a long name. No observed page
errors or external page requests. Not a physical device, screen reader or
cross-engine test. The local PR summary reports the successful final checks,
not the earlier failed attempts.

## Independent replay

Restored the complete integration bundle, ran `git fsck --full`, matched
HEAD to the stopped review and compared all ten ZIP entries byte for byte.
Reviewed the delivered files and graph before execution. No candidate edits.

1. A fresh non-root evaluator used Node 24.19.0/npm 11.17.0, not the peer's
   Node 24.24.0/npm 11.21.3. Cold `npm ci` installed 83 packages.
   `npm ls --all`, 15 tests and build passed. The evaluator cache occupied 22,354,260
   bytes, not a measurement of traffic.
2. Two fresh network-disabled jobs ran `npm ci --offline`: first from the
   evaluator cache, then from just the 83 verified package archives
   (22,297,150 compressed bytes). All 83 SHA-512 digests matched the lock.
   Both runs reproduced the manifest, lock and all three production file
   hashes and passed all 15 tests. No peer cache was transferred.
3. **42/42 checks per replay** in independent Chromium 156.0.8078.159:
   21 state checks each at 1366×900 with keyboard activation and 390×844
   with touch. Checked ordered names and weights, Unicode trimming, duplicate
   removal, exact totals and status, boundaries 1 and 9,999, visible feedback
   on six invalid inputs, reloads and horizontal overflow. Mapped selectors
   to the submitted markup and required exact row text and a visible alert.
   No observed page errors or external page requests.
4. In each disposable replay, changing `<` to `<=` at the 2,000 g threshold
   failed the peer's exact-limit assertion; the other 14 tests still passed.

The private `native-greenfield/` archive contains the source bundle, ZIP,
pre-lock draft, run exports, local proposal, checks, verified archives and
replay instructions. Both tooling purges returned zero. The trial app,
temporary database, job containers, dedicated bridge and working caches
were removed.

## Decision

Keep native networking **experimental and explicit**, with offline execution
as the default. The three live npm tasks now cover a locked repair, adding a
dependency and generating a project from scratch. None needed a SMAT package
resolver. This is not evidence about other ecosystems or private workloads.

The cost of disposal is visible: six Node downloads over HTTPS without a
separate archive checksum check, four clean project installs and three
Playwright browser installation attempts. The package integrity results do
not cover that bootstrap. Actual external bytes and spend are unknown.
Offline replay shows that the reviewed build and tests could run without
egress once dependencies were available. It does not make the peer's
connected installation or lifecycle scripts safe for confidential inputs.
Keep a [restricted installer](stage-11-4-2-native-dependencies.md#optional-restricted-installer-comparison)
and [other ecosystems](stage-11-4-2-native-dependencies.md#trials-and-scoring)
as separate decisions rather than expanding the broker on this evidence.
