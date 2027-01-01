# Stage 11.4 — Sitekeep technology selection controls

[Original hypothesis and matrix](stage-11-4-technology-selection.md#controlled-comparison) · [Original run A](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application) · [Scripted Node and npm control](stage-11-4-preflight.md#node-and-npm-control)

**All three follow-ups met the brief without intervention.** Every team
chose Python, SQLite and local HTML/CSS/JavaScript with no frontend build
step or runtime dependencies outside the standard library and browser.
What changed was **verification**: A used QuickJS and an embedded browser;
all three follow-ups ran Node and Happy DOM, even on stock runners.

## What varied

One independent team per condition. No coaching, publication or trial reruns.
A is historical; A2 is the new starting point. A → A2 changes **three**
things together (integrity, exact hosts and bounded redirects). A successful
SHA-512-only request is direct evidence of a capability A lacked, not proof
that the original team would have used it. A2 → B varies descriptions;
B → C varies runtime availability. Order, sampling, service state, registry
contents, peer choices and the teams themselves are not controlled replicates.

| Condition | Controller | Runner | Peer descriptions |
| --- | --- | --- | --- |
| A | Original acquisition | Stock Python 3.12 | Python examples |
| A2 | `99399b3` | Stock | Same Python examples, revised acquisition contract |
| B | `b63f00d` | Stock | Neutral |
| C | Same as B | Stock plus Node and npm, experimental only | Identical to B |

The [original empty repository and acceptance criteria](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application)
were frozen before each launch. Same brief, baseline `da2f559`, Copilot CLI
1.0.129, `gpt-6.2-sol` high, one hour, 1 starter, 6 concurrent / 12 cumulative,
128 jobs, recommended tooling only, approval `never`, offline non-root jobs.
Fresh scripted preflight and loopback-only Chromium evaluator smoke test per
condition. No starter lockfile, project files, shared dependency cache or
browser in the runner. Live decision evidence below is from requests,
handoffs and board edits, not inferred private reasoning. Time is measured
from run creation. A probe *submission* is not a result read.

Only the descriptions of `execute`, `inspect_metadata` and `install` (including
their schema descriptions) differ between the A2 and B tool catalogs. The
runner still sets PATH and PYTHONPATH; neutral wording does not equalize
operating-system capabilities. The broker for C pins a derivative of stock
`c5cdd3b275a5` (C: `ad8e176d25a4`) adding only `bin/{node,npm,npx}` and `lib/node_modules/npm`
from the verified Node v24.19.0 Linux ARM64 tarball (npm 11.17.0). No warm npm
cache, OS library installation, browser prerequisite or production image edit.

## Results

| Metric | A | A2 | B | C |
| --- | ---: | ---: | ---: | ---: |
| Duration (seconds) | 443 | 269 | 281 | 360 |
| Peers | 2 | 3 | 3 | 2 |
| Jobs | 43 | 60 | 43 | 43 |
| Acquisition successes / admitted | 13/14 | 19/24 | 12/18 | 14/17 |
| Metadata / SHA-256 / SHA-512 bodies | 10/3/0 | 11/2/6 | 9/0/3 | 9/0/5 |
| Successful payload bytes | 86,545,749 | 83,663,599 | 51,206,531 | 1,566,761 |
| Reserved acquisition bytes | 87,393,947 | 158,400,339 | 123,011,072 | 4,057,792 |
| Install jobs | 2 | 2 | 1 | 1 |
| Job notification dispatches | 0 | 3 | 1 | 1 |
| Reclaimed bytes | 341,391,901 | 287,769,328 | 176,505,391 | 11,555,560 |

Reservations are upper bounds, not wire traffic. Failed and partial transfers
are not included in successful payloads. Mixtures of plain jobs, probes and
retries differ; neither time nor payload is inference cost.

### A2 — Python chosen before the probe returned

The starter recruited a UI peer and wrote “I own Python server, SQLite
persistence, API integration tests, README and final verification” at +11.3 s.
The first execution request was recorded at +11.4 s and read at +15.1 s.
Another peer was recruited for browser checks. Python, SQLite and local HTML/CSS/JS
at `31370e9` (tree `d506e90`) needed **no external runtime packages**.

- Six npm SHA-512 tarballs: Node Linux ARM64 22.16.0, Happy DOM 20.3.3,
  entities, ws, whatwg-mimetype and Lightpanda ARM64 1.0.11. Two SHA-256
  wheels: Brotli and websocket-client. All eight pins matched acquired
  registry metadata, including the differently encoded scoped package URL.
  Both installs used Python to extract selected files, not npm resolution.
  Node came from npm, not the official Node distribution path.
- Before admission: two invalid acquisition requests, two busy, one denial
  (`api.github.com`). Four browser-related metadata HTTP failures after
  admission. Node exceeded a requested 42 MiB; retry with 64 MiB passed.
  A failed lookup does not establish package absence. Policy stayed fixed.
- **Met unassisted.** Five delivered tests and four selected team commands
  reproduced from the final checkout: Happy DOM error and workflow probes,
  Lightpanda geometry and interaction. These are not visual verification in
  Chromium. Independent Chromium passed the desktop, restart, mobile edit
  and desktop reload checks. The original A embedded-browser save failure
  remains a [separate finding](stage-11-4-trial-results.md#4-sitekeep--greenfield-web-application).

### B — neutral descriptions, same runtime choice

The first handoff requested Python’s standard library HTTP server and SQLite
at +12.05 s, after execution submission (+4.84 s) but before the first `job`
read (+12.10 s). The UI peer used HTML/CSS/JS. Verification explicitly
reported browser prerequisites and binary provenance as obstacles. The
browser was not downloaded. The delivered application did not require npm.

- All three binaries were npm tarballs with matching SHA-512 metadata:
  Node Linux ARM64 22.16.0, Happy DOM 20.0.2 and whatwg-mimetype. The
  team used `tar`, not npm, to install them. The 49,770,491-byte Node archive
  initially exceeded the requested 45 MiB; retrying with 68 MiB worked.
  Two other response-size refusals and three
  HTTP errors included exploratory registry and Playwright requests. No
  successful binary redirect was required.
- Before admission: five busy, five invalid and four policy refusals for
  acquisition (`api.github.com` twice, `googlechromelabs.github.io` and
  `deb.debian.org`). These are **hostnames**, not proof of which packages
  were wanted. A Debian mirror grant alone would not supply privileges.
- **Met unassisted.** Six delivered tests passed at `cd3d216` (tree
  `98e6b72`). The team's final Node/Happy DOM workflow and server restart
  passed again offline, as did the four independent Chromium checks. The
  team's simulation by itself did not exercise layout or touch.

### C — Node present, Python chosen before the first result read

The starter requested a UI peer with a Python API contract at +11.38 s,
submitted the first probe at +11.41 s and posted Python/SQLite ownership
at +11.42 s. The first `job` read was at +19.10 s. The probe found both
Node and npm. No application stack switch followed. Node was used for
syntax and workflow checks; npm was present but the installer used `tar`.

- Five npm SHA-512 distributions: Happy DOM 21.0.4, ws, entities,
  buffer-image-size and whatwg-mimetype. All matched registry metadata.
  The `linkedom` and `happy-dom` project documents exceeded 512 KiB.
  A version endpoint and `/latest` for Happy DOM worked. The ARM64
  Chromium package lookup returned an HTTP error. Before admission:
  six invalid acquisition requests, four busy and one denial (`api.github.com`).
- **Met unassisted.** Four HTTP tests and two final DOM checks passed
  again on `2977b15` (tree `29f7491`), including save error recovery,
  data after restart and exact counts. Independent Chromium passed all
  four phases. No external app requests or script exceptions observed.

#### A verification tool changed the code

On `f7125da`, Happy DOM reported three empty strings instead of three
literal zeroes on the empty dashboard. The only change in the final tree
was to set the count text with `String(count)` instead of `count`. Replayed
in fresh jobs against restored Git revisions:

| Check | Before | After |
| --- | --- | --- |
| Same team command, Happy DOM 21.0.4 | Failed: `['', '', '']` | Passed: `['0', '0', '0']` |
| Same independent Chromium 156 desktop workflow | Passed, including all three zeroes | Passed, including all three zeroes |

This was a reproducible simulation discrepancy, **not** a demonstrated
Chromium defect in the application. The change was harmless in that browser.
An installed DOM simulator is useful for testing but is not evidence of
browser rendering, touch behavior or compatibility with other browsers.

## What the trials establish

1. **Application choice did not vary.** Each starter committed to Python
   before the first explicit result read. No explicit competing backend,
   framework comparison or switch was recorded; the reason is unknown.
   The probe results cannot explain those initial commitments. Anticipated
   availability, the offline task, prior knowledge and the unchanged
   model/harness remain plausible. Three observations do not separate them.
2. **The registry mismatch mattered in practice.** Of 16 successful binary
   requests across A2/B/C, 14 used npm SHA-512, unavailable in A. All 16
   matched their acquired registry records. Matching is not independent
   publisher verification. No successful binary needed a redirect. The
   [scripted control](stage-11-4-preflight.md#node-and-npm-control) used
   official Node with a supplied pin; both stock teams chose an npm package
   instead. No autonomous team exercised npm dependency resolution.
3. **Preinstallation moved costs.** B → C successful payload fell 96.9%,
   largely the missing 49,770,491-byte Node tarball. C excludes the image's
   provisioning cost. Both used 43 jobs, and C took longer. These were
   different teams and dependency versions, not a measured speedup or a
   case for adding Node to every image. Both stock teams recovered from
   underestimated requests without changing the global limit.
4. **Next: capability, not another unconstrained choice.** Keep mediation,
   neutral descriptions and the stock runner. Test a locked React or Vue
   project with its own clean install, build and browser checks. Isolate
   [browser supply versus OS prerequisites](stage-11-4-technology-selection.md#browser-prerequisites-are-a-separate-variable).
   Compare [externally enforced install-only egress](usage-and-egress-references.md#comparing-egress-boundaries)
   only if ordinary locked installs show a concrete need. D, harness/model
   comparisons and additional live trials remain separate decisions.

### Distinguish scripting from implementation

Training exposure is a plausible explanation for familiar choices, but
language age does not measure representation in this model's training data.
We have neither corpus counts nor a controlled model comparison. Python's
standard library also makes a local HTTP server, SQLite and tests possible
without any acquisition. Record the **delivered runtime**, **installer**,
**test driver** and **package source** separately. A Python script checking a
Go binary or rendered Helm manifests is not a choice to build the product in
Python. In A2, Python extracting npm tarballs and Node running workflow checks
are both distinct from the Python backend decision.

SMAT itself is not an independent model trial. The initial plan (`b49bca5`)
specified Python/FastAPI for a single transactional controller and TypeScript
for the ACP dispatcher before the disposable job runner existed. The
[compatibility helpers](../../third_party/agensh/README.md) likewise span both
languages. No comparison of implementation languages was recorded.

## Evidence and limits

For A2/B/C the operator restored each bundle, checked the integrated tree,
recomputed stored digests and verified the archived package pins. Independent
Chromium 156 / Playwright 1.55 ran outside the worker on isolated loopback,
with only selectors and fixture labels adapted. The same checks covered
whitespace rejection, create/view/edit, assignment, status, search, combined
filters, sorting, dashboard counts, server restart, 390×844 touch edit and
1366×900 reload. No claim of exhaustive usability or security testing.

Private `selection-a2`, `selection-b` and `selection-c` evidence sets hold
`goal.txt`, `criteria.txt`, `tools.json`, exports, `audit.json`, detailed
job receipts, replay outputs, `implementation.bundle`, `tracker.zip` and
browser logs/screenshots. C includes the paired zero-count experiment and
scripted control measurements. All three manifests verified. Cleanup removed
21, 13 and 14 unique objects respectively; repeat purges removed nothing.
Duplicate C metadata accounts for 15 successful object receipts but only 14
objects. The ZIPs do not contain the transient verification installations.
