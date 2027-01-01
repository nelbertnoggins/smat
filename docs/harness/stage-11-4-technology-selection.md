# Stage 11.4 — Does SMAT favor Python?

**Original finding: the runner and acquisition tools make Python easier to use.** Both
free-choice applications used Python, and all three teams that installed
anything used pip and wheels, even to obtain Go. That is evidence of an
uneven starting point, **not** a measured preference of the model or Copilot.
The four tasks differed, each ran once, and none required an npm build.

[Trial results](stage-11-4-trial-results.md#exit-decision) · [Sitekeep evidence](#what-happened-in-sitekeep) · [Changes to test](#changes-to-test) · [Controlled comparison](#controlled-comparison)

**Scope:** the retrospective below describes the **original** four trials
(condition A for Sitekeep). See the [revised control](stage-11-4-preflight.md#node-and-npm-control)
and [follow-up results](stage-11-4-selection-results.md) for subsequent changes.

## Three different choices

| Trial | Application or required stack | How tools arrived | What was verified |
| --- | --- | --- | --- |
| Harbor | Existing MkDocs pilot | 17 wheels including QuickJS-NG; a Node wheel timed out under the old 15 s limit | Real rendering and JS search worker, not browser layout |
| Shiftbook | Existing Go 1.27.5 project | Third-party `go-bin` wheel, not the official SDK used in the separate control | Regression and 504 held-out comparisons, not upstream equivalence |
| Stock | Free choice: Python and Make | Already present; no request | CLI contract including 27 held-out cases |
| Sitekeep | Free choice: Python HTTP server, SQLite, HTML, CSS and plain JavaScript | App needed nothing else. Three wheels for **verification only** | Simulated DOM, embedded browser and separate evaluator browser gave different evidence |

A Python backend is not a Python frontend. Choosing a Python-distributed
JavaScript engine is not choosing Python to implement the application.
Neither existing project is a vote in a language-preference comparison.

## What happened in Sitekeep

**The only failed admitted download was a QuickJS metadata lookup**, not Node
or Playwright. `https://pypi.org/pypi/quickjs-ng/0.12.1/json` returned an HTTP
error. The project index worked. Of 14 acquisition jobs, ten JSON responses
and three wheels succeeded (86,545,749 bytes). Two further requests were
invalid *before* admission; their arguments are unknown. Zero recorded host
denials. No admitted Node or Playwright binary request or installation attempt.
Do not transfer Harbor's Node timeout to this run.

Seconds from controller creation, rounded to one decimal place.
Job rows give request times, not transfer duration or the moment of a decision.
The two peers worked concurrently.

| Time | Evidence |
| ---: | --- |
| +9.5 s | Starter checks Python, SQLite, Node, npm and browsers. Python 3.12.16 and SQLite 3.46.1 available. |
| +15.8–23.5 s | Recruit checks browser tools and requests npm metadata for `playwright-core` 1.49.1 and `chrome-aws-lambda` 10.1.0. |
| +31.5 s | Recruit inspects Playwright Core tarball URL and integrity fields. Runner probe reports Debian 13, aarch64. |
| +36.4–46.3 s | Qt5, `nodejs-wheel` 22.16.0 and Qt6 lookups. Inspected Qt5 Linux wheels were x86-64; Qt6 WebEngine ARM64 wheel alone was 109,536,020 bytes. |
| +48.8 / +56.4 s | Failed QuickJS-NG version lookup, then successful project lookup. |
| +56.5 s | Starter's first successful draft edit. This does not date the initial stack choice. |
| +68.0 / +70.8 s | Recruit requests `nodejs-wheel-binaries` metadata, then the QuickJS-NG 0.18.0.2 ARM64 wheel (2,476,495 bytes). |
| +75.8 / +78.1 s | Recruit records browser constraints on the board, then requests offline QuickJS installation. |
| +83.6 s | Inspection identifies a 57,857,862-byte Node 22.16.0 ARM64 wheel with SHA-256. Its runtime was never tested. |
| +104.6 / +159.7 s | Starter reports the dependency-free application stack, then integrates. The starter later acquires Kaleido and websocket-client. |

The recruit's board observation explains the **verification** choice:

> Real browser unavailable in Debian 13 aarch64 jobs: no Chromium/Firefox/Node and no browser system libs; Qt5 wheels are x86 only, Qt6 browser wheel is 109 MB alone plus Qt/system libraries. Preparing actual JavaScript execution with a lightweight QuickJS wheel and in-memory DOM shim against the local HTTP server (not a browser/layout test).

This was the recruit's assessment, not an exhaustive library audit. The
QuickJS install request preceded inspection of the Node binary candidate.
The starter had already edited the draft 19 seconds before the board note.
Node alone would not supply Chromium. Nothing here establishes that a failed
Node install forced QuickJS, or that this observation caused the starter's
backend choice.

The [independent replay](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application)
reproduced the QuickJS workflow and the starter's Kaleido Chromium 88 layout
probe. The embedded browser's save probe passed live but failed **5/5**
replays despite HTTP 201. Cause unresolved. The isolated evaluator's
Playwright/Chromium 156 desktop workflow passed **5/5** plus a mobile check.
Score application correctness and repeatability of peer checks separately.

**Audit trail.** Private web archive: `goal.txt`, `control.json`, `export.json`
(events, board and workbench), `job-detail.json` (commands, inspected fields
and results), `provenance.json`, `denials.json`, replay logs and `SHA256SUMS`.
All 82 manifest entries rechecked. The chronology uses accepted events and
ordered job records; it is not a model transcript. The local fixture and
private operator evidence are not additional inputs to workers.

## Explanations and how to distinguish them

| Possible influence | Evidence and limit | Discriminating comparison |
| --- | --- | --- |
| Task fit | A single trusted team, offline local assets, modest persistence and no prescribed framework. Standard libraries were sufficient. | Keep the brief identical. Separately test a project where the existing stack is a requirement. |
| Runtime availability | [Job image](../../smat/runner/Dockerfile) has Python, pip, HTTP, SQLite and unittest. Node, npm, Go and Chromium were absent. | Add runtimes only, not dependencies or a browser. Measure application **and** verifier choices. |
| Peer-facing wording | [Install and inspection descriptions](../../smat/tooling.py) show a complete pip recipe and `python -I`; [execute](../../smat/bench.py) advertises `PATH` and `PYTHONPATH`. These are visible to the model. | Vary examples only. The [runner's actual environment setup](../../smat/runner/host.py) stays fixed. Exposure is not evidence the examples caused a choice. |
| Acquisition and installation | SHA-256-only pins, filtered hosts, no redirects, offline native resolvers, bounded files and no symlinks. npm commonly links executables in `node_modules/.bin`. | Test a known locked graph and its actual build commands. No link failure was observed in Sitekeep. |
| Browser platform | Debian slim, ARM64 wheel availability, native libraries, privilege and size are independent constraints. | Compare the same pinned browser with and without its OS prerequisites. |
| Model or harness | Copilot CLI 1.0.129 and `gpt-6.2-sol` high throughout. No contrast. | Stage 13: vary one at a time, only with equivalent access and tool exposure. |

## Changes to test

These are proposed fixes and checks, **not** explanations retroactively
assigned to the agents. Freeze the original configuration before changing it.

1. **Neutral descriptions.** Replace language-specific recipes with input
   paths, output contract, limits and a requirement to parse untrusted JSON
   as data. Keep real runtime behavior discoverable, including environment
   variables. Snapshot the MCP descriptions as delivered to peers and check
   that no other prompt, permissions or tool behavior changes in B.
2. **Accept SHA-512 integrity alongside SHA-256.** The recorded npm
   [Playwright Core release](https://registry.npmjs.org/playwright-core/1.49.1)
   inspection returned `dist.integrity` (`sha512-` plus base64) and a legacy
   SHA-1 `shasum`. A later registry check matched the four inspected fields
   and confirmed no `dist.sha256`. Neither pin fit A’s acquisition contract.
   This is a demonstrated format mismatch, not a recorded refusal. Test a
   pinned npm tarball with standard SHA-512 integrity, keep SHA-256 object
   identity, verify while streaming and record the supplied pin and source.
   Check cache hits too. Reject malformed, weak-only, ambiguous or mismatched
   pins without publication. Never substitute an unverified first download.
   Integrity does not establish publisher identity.
3. **Review distribution routes** using the [destination comparison below](#destination-and-redirect-review).
   Check pin discovery, response type, compressed size and redirects for real
   versions before proposing new hosts. A host change alone does not let npm
   or Playwright contact the internet from a job.
4. **Test installation and replay independently.** Record unsupported links,
   missing native libraries, unavailable platforms, root-only writes and
   budget failures separately. Check a fresh offline job, not just installer
   exit status. Do not relax link validation or grant root as a shortcut.

### Destination and redirect review

The [Debian-filtered GitHub snapshot](copilot-destinations-debian.md) is a
review baseline, not an executable allowlist. GitHub controls process egress;
SMAT's [exact-host filters](stage-11-launcher-skill.md#limit-peer-destinations)
apply to mediated requests. In A, the [transport](../../smat/sources.py)
rejected redirects and query strings. **No redirect chain was measured in
Sitekeep.** Check these routes separately with authorized public fixtures:

| Route | Baseline A and proposed checks before changing policy |
| --- | --- |
| Node and npm | `registry.npmjs.org` was recommended; `nodejs.org` was not. Check official ARM64 archive, checksum discovery and actual direct versus redirected delivery. A PyPI wrapper is a different source. |
| Playwright | Neither `cdn.playwright.dev` nor `playwright.download.prss.microsoft.com` was recommended by SMAT. Trace the pinned revision's CDN, redirect targets and fallback mirrors separately. A path such as `storage.googleapis.com/chrome-for-testing-public` is not authority for all of Google Storage. |
| GitHub distribution | Distinguish [Packages and Actions artifacts](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) from [release assets](https://docs.github.com/en/rest/releases/assets#get-a-release-asset), which may stream or redirect. GitHub lists `npm.pkg.github.com` separately from 20 `productionresultssa…blob.core.windows.net` Actions accounts. Check the actual storage destination, including Microsoft/Azure Blob where applicable. Do not assume all packages use those accounts or authorize `*.blob.core.windows.net`. |

If redirects prove necessary, test a bounded hop count and loop rejection.
Reapply the appropriate allow/deny rules, HTTPS, public address screening,
connection pinning and TLS checks **before every hop**. Share one deadline
and transfer budget; verify final bytes against the original pin. Test a
permitted first host redirecting to a denied destination. Do not forward
credentials or persist signed locations. Report sanitized host, hop, status
and block reason. Signed query URLs remain unsupported pending separate
review under [Stage 11.5](stage-11-5-public-resources-and-research.md#public-transport-and-limits).

### Browser prerequisites are a separate variable

[Playwright distinguishes browser downloads from OS dependencies](https://playwright.dev/docs/browsers#install-system-dependencies).
`install-deps chromium` uses the system package manager on Linux;
`install --with-deps chromium` combines that step with browser installation.
An operator reports **roughly 300 MB of files on Ubuntu** for working
Chromium prerequisites. This is a planning estimate, not a measured Debian
ARM64 download or installed delta. The [later budget increase](stage-11-4-preflight.md#large-tooling-control)
addresses archive and installation size, not missing OS dependencies.
The browser binary, shared libraries, fonts and caches have different costs.

In a separate disposable image build, inventory missing packages and measure
compressed downloads, installed image delta, task storage and scratch
separately. Hold Node, Playwright, Chromium revision, distribution and CPU
fixed. Compare launch, layout, save and restart in the bare image versus an
image with **only** the required system packages added. Keep browser bits
identical; if supply fails, record that separately before a pre-supplied
launch control. Repeat in clean non-root offline jobs. No evaluator browser
in the worker image, runtime privilege escalation or host package changes.

## Controlled comparison

[Results for A2, B and C](stage-11-4-selection-results.md) are separate from
this design. D–F and the locked project have not run. For comparisons to C,
reproduce its historical budgets or rerun C under the new ones; do not
attribute a simultaneous change in budgets and runtime to runtime alone.

**Revised order.** Resolve the known integrity mismatch **before** comparing
runtime availability. First support SHA-512, review and extend exact origins,
then add controlled redirects for pinned distributions. Exercise official Node
and a registry tarball with offline npm in a scripted cold control. Record
remaining blocks before A2. Leave budgets, link rules, native resolution,
privileges, network isolation and browser prerequisites unchanged.

Replay **the identical maintenance tracker brief**, not a framework request.
Use private `goal.txt` (file SHA-256 `ec79c27a651f9538a212a2cadb170606c4adddd14817858244cfdfb9e61f552b`),
empty `da2f559` and the archived runner digest except for stated variants.
Historical controller `0417c8c` applies to A only.
No prior solution, board, evaluator or technology suggestions. Freeze the
served MCP descriptions and record image, tool, harness and model versions.

| Condition | Experimental change | Compare with |
| --- | --- | --- |
| A — observed | Stock image and original descriptions | Historical baseline; repeat contemporaneously if possible |
| A2 | Stock image, original examples, improved acquisition | A: combined acquisition changes, not individual effects |
| B | A2 with neutral descriptions only | A2: effect of examples |
| C | B plus Node.js and npm, no warmed cache or framework | B: runtime availability |
| D | C plus Go | C: broader choice of installed runtimes |
| E — Stage 13 | C, different model on same harness | C: model |
| F — Stage 13 | C, same model on different harness | C: harness |

Run **A2, B, C** in that order with the same improved acquisition contract,
including necessary pin and redirect wording. A2 retains A's language-specific
examples. Hold the rest fixed across B and C. Do not compare A directly to B
as a prompting-only change. Historical timing and provider drift may affect
A versus A2. D is optional; keep browser experiments separate. For E/F report
provider or prompt differences that cannot be held constant.

- One starter, six concurrent and twelve cumulative peers allowed, same
  recruitment guidance, 3,600 s, shared Git, fresh task and cold store,
  recommended tooling only, unchanged [budgets](stage-11-4-preflight.md#streaming-preflight-limits),
  offline non-root jobs, no steering, publication or operator retries.
  Peers may retry requests within their existing budgets.
  Keep the same hidden browser checks. Require separate live approval.
- Record first observable stack proposal or edit relative to environment
  discovery, stated alternatives and switches, final backend, frontend,
  build and verification stacks. Mark absent rationale unknown. Record
  peers, duration, job counts, transfers, rejected requests, source and pin,
  size, unassisted outcome and clean replay results including failures.
- A single run per condition is exploratory. For preference claims, agree
  repeats in advance, interleave conditions and report every outcome and
  version change. A valid dependency-free solution is a success; unchanged
  choices do not prove a model bias or prove that npm works.

**Then test capability, not preference.** Use an existing React or Vue
repository with a committed lockfile, documented clean install, build and
browser tests. Establish an independent known-good baseline and run the
unchanged checks on the submitted tree. Identify the first blocker and
compare fixes one at a time. If ordinary locked projects repeatedly fail on
native resolution, [compare externally enforced install-only egress](stage-11-4-trial-results.md#what-to-investigate-next)
under separate approval. A firewall cannot supply missing libraries or root
privileges. Retain mediated acquisition and offline builds and tests meanwhile.
