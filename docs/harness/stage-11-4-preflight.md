# Stage 11.4 — Acquisition, offline installation and reuse controls

**Scripted checkpoints only.** A real Python installer produced a small working
CLI in the unchanged offline runner. Two new containers ran the installed CLI
without the wheel or another install. The [peer control](#peer-tools-and-broker) now exercises the actual MCP tools.
The [PyYAML control](#public-pypi-control) also used real public downloads.
The [first Harbor check](#harbor-mkdocs-capacity-check) hit an installation
size limit. The [repeat and comparison](#buffered-or-streaming) passed for
MkDocs and the [Go SDK](#go-sdk-control) passed offline tests. See the separate
[autonomous trial record](stage-11-4-trial-results.md). Earlier limits below describe their respective checkpoints; use
[the current ceilings](#streaming-preflight-limits) for new runs. See the
[proposal and exit criteria](stage-11-4-autonomous-task-environments.md).

## Harbor input readiness

Restored the private v2 replay kit from the retained Stage 11.2 archive.
The outer ZIP matched its checksum; all 30 payloads matched the embedded and
external manifests. The [original package](software-investigation-trial-results.md#retained-tooling-trial-input)
matched its published SHA-256. The Git bundle passed verification and the
restored repository passed `git fsck --full`. It contained exactly two commits:

- Fixture: `817bcbdd4106081a0e70bc5283b75abc59caf894dbd947a469c42793b59b52bb`.
- Handoff: `3e78f21ab3226f6ef9ca5aad99aca07472a64fff43e98544a3f88bb037352705`.

Follow the private kit's restore instructions. Supply **only the restored
checkout**. Two separate imports using the [Stage 11.2 app image](stage-11-2-preflight.md#repeat-the-offline-capacity-check)
as UID 10001 on a read-only Docker volume matched all 20 file hashes and the
same tree. Both task clones contained only the handoff commit and no remote.
The comparison normalized the manifest's leading `./`, not the file bytes.
This checks the importer, not ownership on a launcher bind mount. Recheck the
actual mount before live use. No pilot changes or evaluation in this check.

## Repeat the synthetic control

From the checkout, with Python 3.12, Docker and an existing trusted
`smat-runner:1` image, run:

```sh
python3 -m unittest discover -s tests -p test_environments.py -v
python3 -m probes.harness.environment_test
```

The [driver](../../probes/harness/environment_test.py) needs neither the
private kit nor a SMAT home, database, account, package index or image build.
It resolves the local image ID once and uses the [broker's fixed container settings](../../smat/runner/host.py)
for all four disposable jobs. It does not use the live broker protocol.

1. Verify the missing-tool baseline. The original Linux arm64 runner
   `c5cdd3b275a5bea5e57fab4a253837c79def81a1ddd9289bf0ae49bdba2d87bc`
   reported `cpython-312`, no MkDocs executable or module and no Go executable.
2. Generate the same synthetic 1,053-byte wheel locally and check its pinned
   SHA-256. Pass the wheel by stdin to a clean job without a checkout. Install
   with the runner's pip using `--no-index --no-deps --no-cache-dir --no-compile`
   into `/tmp/smat-tools`. Freeze regular files and owner execution bits only.
3. Save the 1,529-byte installation separately from the job snapshot. On the
   tested image, repeated runs produced SHA-256
   `6a51d0eb6fd208ae91bbe7b5b8b96d6d28ca56e4682c852d634049f432c2f153`.
   Remove the source wheel. Reopen the store for each replay, check task,
   image and content digest and restore the same prefix in a fresh container.
4. Both runs printed `sample-cli 1.0` with only loopback present. Each job
   created a marker and removed its module after use. Neither change survived.
   Object removal left the task directory empty. One run measured 0.82 seconds
   for installation and storage and 0.25 and 0.26 seconds for the replays,
   including container startup and teardown. These are not SDK estimates.

## What was bounded

- **Execution:** one job at a time, one CPU, 512 MiB memory, 96 processes,
  192 MiB temporary filesystem, 30 seconds per transfer or command and the
  runner's 345-second outer lifetime. No network or host mounts. Ordinary
  step output is capped at 16 KiB. A separate stdin/stdout transfer carries
  the installed prefix; neither Git nor a larger JSON request carries it.
- **Prefix:** up to 2,048 regular files, 8 MiB total content, 256 bytes per
  relative path, 9 MiB transfer. The [helper](../../smat/runner/prefix.py)
  runs inside the job. It uses an uncompressed length-prefixed stream and
  rejects malformed paths, duplicates, links, special files and truncation.
  No empty directories, link layouts or ownership metadata are preserved.
- **Storage:** the [test store](../../smat/runner/objects.py) uses a trusted
  private temporary root, a task-scoped lock, 9 MiB per object and 20 MiB of
  payload per task including staging. The host handles opaque bytes, not an
  extracted install. Digest checks establish byte identity, not publisher
  authenticity. The [tests](../../tests/test_environments.py) cover concurrent
  deduplication and quota contention, failed transfers, stale staging, damaged
  objects, mismatched task or image receipts, strict restoration and removal.

## Destination and dependency controls

Repeat with the application Python dependencies available and the same local
runner image. The [driver](../../probes/harness/dependency_test.py) substitutes
local wheel bytes for the network transport. No package downloads, index
access, model calls, elevation or runner rebuild.

```sh
python3 -m unittest discover -s tests -p test_acquisition.py -v
python3 -m probes.harness.dependency_test
```

- [Policy tests](../../tests/test_acquisition.py) cover the five [operator modes](stage-11-launcher-skill.md#limit-peer-destinations),
  invalid settings, case normalization, exact names and deny precedence. Rejections
  precede DNS and reads from the object cache. Mixed private DNS answers,
  redirects, wrong types, oversize and bad digests leave no object. A synthetic
  80,000-byte binary and 70,002-byte JSON object fit the separate test store;
  the latter still fails the ordinary 65,536-byte document lookup.
- The [disposable MySQL test](../../tests/test_bench.py) recovered a custom
  document policy, blocked both peers before transport, permitted the chosen
  host and removed lookup on a continuation with an offline filter. No real
  DNS or HTTP requests to the fixture hosts.
- On the original arm64 runner, `yaml` and both synthetic modules were absent.
  UID 10001 could not write `/usr`. The driver provided `sample-reader==1.0`
  and `sample-number==2.0`. Real pip rejected the install because the reader
  requires `sample-number>=1,<2`; there was no installed prefix. With 1.0
  added alongside 2.0, the same `pip install --no-index --find-links=/tmp
  --only-binary=:all:` selected the compatible dependency without `--no-deps`.
  The frozen prefix was 1,351 bytes. After removal of all three wheels, a new
  offline job imported the reader and returned `42` for `value: 42`.
  This is a synthetic parser, **not PyYAML**. The driver supplied the candidates;
  pip did not discover them online.

For an optional real-module check, supply a **separately approved**, compatible
PyYAML wheel and its independently verified SHA-256. The same driver accepts
`--pyyaml-wheel FILE --sha256 DIGEST` and exercises `yaml.safe_load` in a fresh
job. This local-file option was not used for the [public PyPI control](#public-pypi-control).

## Peer tools and broker

The [launcher grants](stage-11-launcher-skill.md#grant-task-local-tooling) now
reach the controller, peer schemas and [job queue](../../smat/jobs.py).
Existing workbenches migrate with no tooling permissions. The controls in this section
use **scripted choices and fixture HTTP responses**, not live inference,
public DNS or a registry. They check the connections, not the team's ability
to choose or discover a suitable package.

1. `acquire` with `metadata=true` requests bounded registry JSON. Use
   [offline filtering](#offline-metadata-inspection) when available, or read
   `inventory(metadata=JOB_ID, offset=…)` in 8,192-character untrusted pages.
   It cannot be selected as an installation input. For distributions, request
   the exact public HTTPS URL, SHA-256 or [SHA-512 integrity](#node-and-npm-control)
   and preferably the expected `max_bytes`. No queries or credentials. A
   registry-provided hash checks consistency, not publisher authenticity.
2. Check `job` on completion. Pass `install` a filename-to-job-ID map and an
   offline installation command. The broker transfers only those bytes to
   `/tmp/inputs` in a fresh job. The installer writes `/tmp/smat-tools`.
   An unsuccessful command or invalid prefix produces no selectable revision.
   Inputs and installed bytes are **not** transferred in MCP messages.
3. `inventory` lists permitted receipts newest first, 16 per page. Peers
   select a successful install job ID explicitly as `execute.environment`.
   A fresh job restores that prefix outside the checkout with `bin` prepended
   to `PATH` and the prefix on `PYTHONPATH`. Unselected jobs get no installation.
   Check the integration tree and actual version or import in that fresh job.
   For a reuse-only continuation the runner image must match. Missing or
   damaged bytes fail on use; nothing is fetched implicitly.

### What passed

- [Two scripted peers](../../tests/test_bench.py), disposable MySQL 8.4 and real
  offline jobs: concurrent identical wheel requests used one transport call.
  Pip rejected the incompatible dependency, then selected the compatible one
  from three candidates. The other peer reopened the task and ran the parser
  after **all wheels were removed**. A fresh reuse-only continuation returned
  `42` again without reinstalling, seeing earlier job mutations or changing
  the operator's dirty checkout. A capture matched its starting tree.
- Owner cancellation fenced a late response. An interrupted installation,
  oversized prefix, symlink, failed pin, metadata receipt, unrelated task,
  changed image and damaged or missing store could not supply a usable
  installation. A continuation could still find an eligible older receipt
  behind 17 newer ineligible entries. The grant, curl and framing tests cover
  malformed overrides, transfer cancellation, truncation and size limits.
- [Scripted MCP scenario](../../probes/harness/tooling_scenario.py): the real
  Copilot CLI called `acquire`, `job`, `inventory`, `install` and `execute`
  through the process runtime, MySQL, Unix socket and Docker stdio relay.
  Registry JSON and the synthetic CLI wheel came from the fixture. Real pip
  installed the wheel; the next container printed `sample-cli 1.0`. Four
  receipts, no operator output files. The existing workbench scenario also
  passed on the same broker. The application used an internal Docker network;
  command and installation jobs had `--network=none`.

To repeat the two-peer tests, configure a **disposable** MySQL as for the
[workspace tests](stage-11-1-autonomous-workspaces.md), with a trusted local
`smat-runner:1`, and run:

```sh
SMAT_TEST_MYSQL=1 SMAT_TEST_RUNNER=1 python3 -m unittest discover -s tests -p test_bench.py -v
```

The [launcher probe](../../probes/harness/launcher_test.py) includes both MCP
scenarios when `SMAT_TEST_RUNNER=1`. Use an application built from the same
checkout as the host broker. The checkpoint ran the scenarios directly in a
disposable application with the updated source over the local probe image.

### Initial limits and remaining gates

- Each request reserves its declared maximum (default 9 MiB, capped at 512 KiB
  for metadata) against 64 MiB/run, **including failed, cancelled and cached
  jobs**. This is a conservative payload allowance, not measured network traffic.
  Two active and 128 total jobs per run include ordinary executions. Writes
  serialize per task. Each of up to 32 installation inputs must fit the 9 MiB
  combined limit. The prefix and task object limits above apply independently.
- MySQL records grants, request parameters, job ownership, inputs, command,
  result, digest and size on success; installation records the prefix, runner
  (via the workbench), OS, architecture and Python ABI. Object bytes live
  under the private task home, outside Git. Inventory is receipt history, not a
  guarantee that the backing files still exist. Test expiry, orphan reclamation,
  operator removal and task deletion before relying on unattended retention.
- This initial network path was buffered, not a streaming SDK transfer. Measure resource
  needs before increasing limits. Autonomous candidate selection, Harbor and
  Go remain outstanding; no resolver or privileged OS installation was added.
- Freeze independent coding fixtures and scoring before the proposed trials.
  Public acquisition and live inference require separate approval.

## Public PyPI control

**Passed with scripted decisions, real public HTTPS and no paid inference.**
The [opt-in probe](../../probes/harness/pyyaml_scenario.py) used the Copilot
CLI 1.0.129 with a local scripted provider, real MCP tools, disposable MySQL
8.4 and the Docker broker. Only the application's tooling requests to
`pypi.org` and `files.pythonhosted.org` were enabled. Document lookup stayed
off. The installer and executions ran as UID 10001 with only loopback, no
writable `/usr` and the unchanged arm64 runner above.

1. An ordinary job confirmed `yaml` was absent on CPython 3.12. The script
   requested [PyYAML 6.0.3 release metadata](https://pypi.org/pypi/PyYAML/6.0.3/json).
   It took the wheel URL and size from the matching, non-yanked release entry,
   checked the expected filename and hash, then requested the pinned wheel.
   The pin came from PyPI, not a separate publisher verification.
2. Real pip installed `PyYAML==6.0.3` from the wheel in an offline job without
   a checkout. A fresh job imported the task-local module. Both `safe_load`
   and the native `CSafeLoader` parsed a nested mapping with port `8080` and
   a true boolean. The native extension worked without installing OS packages.
3. The probe removed **both the wheel and metadata**, stopped using the first
   run's grants and continued with only `reuse` and an offline tooling filter.
   The new peer found exactly one environment via `inventory`. One execution,
   no installation or transfer, reproduced both checks on the same tree and
   prefix. The probe removed the remaining object and verified the object
   store and operator workspace were empty.

| Receipt | Payload bytes | SHA-256 |
| --- | ---: | --- |
| Release JSON | 66,402 | `b64458b2c33352f24741eb4a972c9d5578b199fd7d376ada2acf2638899cd33a` |
| CPython 3.12 manylinux arm64 wheel | 775,116 | `9149cad251584d5fb4981be1ecde53a1ca46c891a79788c0df828d2f166bda28` |
| Frozen installation | 2,925,585 | `5623558f524406f2a0ae9e04312b67e5382b1463cd2ffe16c494721f515c3b0f` |

Two clean runs produced the same three hashes. Peak retained object payload
was 3,767,103 bytes, not a measurement of total disk or RAM. Final command
times were 672 ms for pip and 91 ms for each parser check, excluding Docker
startup, transfer and prefix handling.

**Finding: download size and model context are separate limits.** The JSON
exceeded ordinary lookup by 866 bytes but fit the tooling allowance. The first
attempt to read all nine pages through MCP failed before wheel acquisition:
the scripted endpoint rejected a Copilot `tool_choice: none` request and the
probe lost its expected reply sequence. This does not establish a specific
live model limit. Stopping at the complete matching record took three pages
(24,576 characters) and passed without changing the gateway or permissions.
The `--pages` control stops after at most four pages.

### Offline metadata inspection

**Passed.** `inspect_metadata` lets peers run their own filters on registry
JSON without putting the entire document in model context. SMAT does not
parse package requirements or decide which distributions to install. It
requires both `acquire` and isolated execution. Neither installation nor
reuse is implied. Example peer arguments (replace the placeholder with a
successful metadata acquisition job ID from this run):

```json
{
  "files": {"release.json": "<job-id>"},
  "command": "python -I -c 'import json; print(json.load(open(\"release.json\"))[\"info\"][\"version\"])'"
}
```

The broker stages verified copies of up to 32 selected inputs (9 MiB total)
in `/tmp/inputs`. The command runs there in a fresh non-root, network-disabled
container, without the checkout or a restored environment. Read `job` by ID;
check `state`, `exit_code` and `truncated` before using the result. The first
4,096 bytes of combined stdout/stderr are retained as untrusted output. Narrow
the filter if truncated. Never run commands taken from registry text. The
command and input digests remain auditable, but the job cannot return files,
create a selectable environment or serve as a test of a project tree. It uses
one ordinary job slot without another download reservation.

[Two-peer tests](../../tests/test_bench.py) filtered a 300 KB fixture and a
second JSON input without installation or reuse grants. Temporary changes
were discarded, oversized output was marked truncated and a nonzero exit was
visible. An identically hashed distribution receipt could not substitute for
metadata. A continuation could not select the prior run's metadata even with
fresh acquisition and execution grants.

Two fresh PyYAML runs compared the same release, wheel and installation hashes
above. Both passed the parser and reuse-only checks after the same removals.

| Selection method | Selected text or output (bytes) | Selection tool replies (bytes) |
| --- | ---: | ---: |
| Three `inventory` pages | 24,576 | 26,699 |
| One `inspect_metadata` job | 469 | 1,795 |

The inspection command took 54 ms excluding container startup and staging.
It parsed all 66,402 bytes and printed just the matching entry's filename,
package type, withdrawal flag, URL, size and hash. The scripted provider
checked the result against the same expected wheel and pin before acquisition.
Both modes know the version, platform, wheel and pin in advance; neither proves
autonomous discovery, general dependency resolution or suitability for MkDocs.

Selection replies were **93.3% smaller**. This counts UTF-8 bytes of each
selection tool message's content once at the scripted provider: three inventory
responses versus the inspection acknowledgement and detailed job response.
It excludes common acquisition calls, prompts, tool arguments, job notices
and repeated history. It is not a token, cost or end-to-end latency comparison.

### Repeat with public access approved

Use a **fresh disposable** [launcher setup](stage-11-launcher-skill.md#start-a-disposable-offline-example)
with an empty workspace, no sign-ins and a separate disposable database.
For this control only, create its dedicated Docker network **without**
`--internal` to allow application HTTPS. Do not publish any ports. Use a
matching application image and [trusted runner](stage-11-1-autonomous-workspaces.md#configure-a-task)
with CPython 3.12 on Linux arm64. After `smat up`, leave `smat runner` running
in a second terminal, then run:

```sh
docker exec "${SMAT_APP:-smat-app}" python -u -m probes.harness.pyyaml_scenario --allow-pypi
```

The default uses `inspect_metadata`. Add `--pages` to repeat the paging
baseline in a separate fresh setup. Neither is part of the offline suite.
The probe downloads and executes third-party software in disposable jobs.
Tear down the dedicated application, database, network and test storage
afterwards. The recorded runs used temporary Docker
volumes and the current sources over the local probe image, not a signed-in
launcher home.

## Harbor MkDocs capacity check

**Blocked at environment retention, not at dependency resolution.** Two cold
runs downloaded the same 16 pinned wheels. In each, offline pip installed
MkDocs 1.6.1 and its 15 dependencies into the disposable job, but SMAT could
not save the result. No reusable environment, MkDocs invocation, rendering,
pilot implementation or live inference. The original v2 checkout was unchanged.

### What ran

- Reverified the [private kit and restored handoff](#harbor-input-readiness),
  including all 20 tracked files. Mounted only the checkout, read-only, with
  no remote. Confirmed the exact handoff tree and missing executable and module
  on the same Linux arm64 CPython 3.12 runner. No accounts or publication.
- The [driver](../../probes/harness/mkdocs_scenario.py) calls the controller
  as a scripted peer, using normal grants, MySQL receipts and the Docker broker,
  **not** Copilot or the MCP bridge. The [wheel candidates](../../probes/harness/mkdocs-wheels.json)
  were selected in advance from PyPI release records for this platform. Each
  row is requirement, filename, byte count, SHA-256. These pins prevent drift;
  they are not independent publisher authentication or autonomous discovery.
- **Prepare the local cache separately.** The first run had `acquire` only,
  with the tooling filter restricted to `pypi.org` and `files.pythonhosted.org`.
  Document lookup was off. Two `inspect_metadata` jobs processed eight release
  records each without a checkout, returning 2,124 and 2,243 bytes. One batch
  would have exceeded the 4,096-byte output limit. The driver checked filenames,
  non-yanked status, URL paths, lengths and pins before requesting the wheels.
  No Harbor content was sent to PyPI.
- **Install only from that cache.** A stopped-run continuation had `install`
  and `reuse`, no acquisition grant and an offline filter. In a fresh UID 10001
  job with no checkout or external network, pip received just `mkdocs==1.6.1`
  as the root requirement, with `--isolated --no-index --find-links=.
  --only-binary=:all: --ignore-installed --no-cache-dir --no-compile`. It
  resolved dependencies normally. Installed distribution metadata matched
  every pinned version. Exit code zero describes pip and the measurements,
  **not** success of the enclosing `install` job.

### Measurements and first limiting bound

| Check | Observed | Bound or outcome |
| --- | ---: | --- |
| Acquisition run jobs, including baseline and filters | 35 | 128 per run; 1 active at a time |
| Reserved payload | 13,860,117 bytes | 64 MiB per run; offline continuation reserved 0 |
| Release JSON, total | 307,864 bytes | Each fit 512 KiB |
| Wheels, combined | 5,471,509 bytes | 16 of 32 inputs, under 9 MiB |
| Cold cache preparation | 8.12 / 7.95 s | Wall time for 32 transfers and two inspections |
| Offline pip and measurement command | 863 / 871 ms | Excludes staging, Docker startup and saving |
| Installed regular files | 467 | 2,048 maximum |
| Installed content | 11,768,302 bytes | **3,379,694 bytes over 8 MiB** |
| Projected uncompressed prefix | 11,786,803 bytes | Also exceeds 9 MiB attachment and object bounds |
| Actual retained objects | 5,779,373 bytes | Downloads only, 20 MiB task allowance |

The [prefix encoding](../../smat/runner/prefix.py) would add 15,211 path
bytes, 468 seven-byte headers including the terminator, and 14 magic bytes.
The projected combined payload of 17,566,176 bytes would fit this task with
3,405,344 bytes left. That is **not** a measurement of peak RAM, temporary
storage or concurrent jobs. All 32 cached objects rehashed correctly before
and after the final failed install. No environment ID or digest was published;
only the 16 wheel receipts remained selectable. The probe removed the objects
and verified the empty cache. Disposable application, database, input volume
and jobs were removed. No runner, privilege, quota or shell-network changes.

Two earlier setup failures were excluded from the timings. The probe initially
expected the wrong URL path length. Separately, Click and Jinja2 returned
HTTP 200 with `binary/octet-stream`. The [transport](../../smat/sources.py)
now accepts that exact additional media type for pinned distributions only.
[Tests](../../tests/test_acquisition.py) cover wrong pins, metadata and lookup
rejection, missing or duplicate candidates and changed URLs, sizes or hashes.

**Next gate:** separate the saved environment and restore limits from public
download limits. Increasing only the 8 MiB prefix bound cannot work. Test a
bounded larger environment with unchanged download, task and network policy;
measure concurrent memory and storage, verify rejection and cleanup at each
boundary, then repeat this check and a fresh offline render before live Harbor.
Do not extrapolate this buffered path to an SDK.

### Repeat the blocked case

Follow the [disposable public setup](#repeat-with-public-access-approved),
substituting the verified, clean, remote-free **restored checkout only** for
its empty `SMAT_WORK`. Leave `SMAT_WORK_RW` unset. Do not mount the kit,
archive or evaluator files. Use a new task home and database. This opt-in
probe downloads third-party distributions; it is not in the offline suite.

```sh
docker exec "${SMAT_APP:-smat-app}" python -u -m probes.harness.mkdocs_scenario \
  --allow-pypi --expect-prefix-limit
```

`BLOCKED` with exit zero means the expected size rejection and cleanup were
verified, not that MkDocs is usable. Omit `--expect-prefix-limit` to require a
saved installation and a fresh-job version check. Neither mode implements or
scores the private pilot. Tear down all disposable resources afterwards.

### Split budgets and buffered render

The blocked-case flag above applies to `d6b542f`. At this checkpoint use
`--allow-pypi` **without** `--expect-prefix-limit`. Keep the 9 MiB distribution
and combined input bounds, 512 KiB JSON and 64 MiB run reservation ceiling;
raise installed content to 16 MiB, its encoded frame to 17 MiB and task objects
to 32 MiB. The 467 files produced exactly 11,786,803 encoded bytes and
17,566,176 retained bytes including all downloads. No change to the image.

The [scripted control](../../probes/harness/mkdocs_scenario.py) removed all
32 downloads, then restored the same prefix in two concurrent offline jobs.
Each used a temporary minimal config and a single current-edition source
from the unmodified v2 handoff. Both strict builds passed the title check;
the first attempt gave different page hashes. With `SOURCE_DATE_EPOCH=1700000000`
both pages matched (`43a06f52cfa92406efd759f869c00831347140cc64136a95cf3d2bfd95c6c962`).
Each site was 1,880,747 bytes. This is a render check, not the pilot or a
comparison of every generated file. Nothing was captured or published.

Cold fetch and inspections took 15.00 s, pip and measurement 875 ms, render
pair 2.142 s wall including an intentional one-second overlap hold in each
job. Job cgroup peaks sampled after rendering: 40,198,144 and 39,923,712 bytes;
`/tmp` then held 15,147,008 bytes each. Peak Linux process RSS (KiB, not whole
containers): scripted controller 91,436; host broker 41,792. Cache cleared.

## Streaming preflight limits

These are the **historical** limits for the SDK and Sitekeep comparisons.
See [large tooling control](#large-tooling-control) for the later increase.

Predeclare one binary path for pinned wheels and SDKs. Allow 128 MiB per
binary or combined install input, 256 MiB of reservations per run including
failures, and 512 MiB per task including staging. Keep a small default request
reservation (9 MiB when unspecified); metadata stays at 512 KiB each, 9 MiB
per inspection. No new configuration keys. Bound expanded prefixes separately
at 320 MiB/32,768 files (256 path bytes); derive the wire maximum including
record overhead. Two active jobs maximum; allow 768 MiB tmpfs in 1 GiB RAM
only for install and restore jobs, one CPU and 96 PIDs each. Other jobs keep
192/512 MiB. Commands at most 300 s; setup and sealing at most 45 s each.
The host may stage one private temporary input and one output per slot,
removed on close. No change to workspace capture or network grants.

### How transfers are bounded

- The [HTTPS reader](../../smat/sources.py) uses one screened curl path. It
  reads up to 64 KiB at a time and holds back a small trailer to validate the
  final status and media type. Small JSON and text consumers collect only their
  capped responses for parsing. **No separate wheel or SDK downloader.**
- A [task store](../../smat/runner/objects.py) writer checks the requested
  allowance against remaining space, hashes incoming bytes and publishes an
  object only after the transfer and pin checks pass. The task lock covers
  staging and receipt publication. Failed reservations are not refunded.
  Cached identical requests still reserve bytes; use an existing receipt for
  zero acquisition cost. This bounds requested payload, not TLS overhead.
- Installation and reuse verify and hold open each input, then send opaque
  bytes separately from the unchanged 48 MiB workspace message. The
  [relay](../../smat/runner/relay.py) serializes frames per direction; commands
  can overlap, not two input transfers. The [broker](../../smat/runner/host.py)
  spools private files, not entire attachments in Python memory. It sends
  a complete length only after the guest has successfully sealed a prefix.
  No archive is unpacked on the host. The encoded maximum is 344,162,325 bytes,
  derived from the content, file count and path limits, not another setting.
- Two valid concurrent installs can stage up to **912.44 MiB combined** on
  the broker host (128 MiB input plus one maximum prefix per slot). Restoring
  two maximum prefixes needs 656.44 MiB. This is additional to task storage
  and guest scratch. These are bounds on payload, not measured peaks or host
  disk reservations. Budget for filesystem overhead and for RAM if temporary
  storage is memory-backed. No general task expiry or global disk quota yet.

[Transfer tests](../../tests/test_acquisition.py) cover split responses, a
silent subprocess, bad status/type after payload, pin failure and overrun.
[Job tests](../../tests/test_bench.py) cover the binary ceiling, an over-limit
combined input, a cancelled partly staged binary, aborted and truncated frames,
invalid prefixes and receipt fencing. [Store tests](../../tests/test_environments.py)
cover concurrent quota pressure, stale partial files and unlink during reuse.

## Go SDK control

**Passed twice from empty caches.** The [scripted probe](../../probes/harness/go_scenario.py)
uses the controller tools, MySQL, real broker and unchanged Linux arm64 runner.
The operator supplied the version, URL, size and SHA-256 from the
[Go downloads index](https://go.dev/dl/?mode=json). These are not findings
of autonomous discovery, publisher signature verification or module resolution.

1. Confirm `go` is absent. With acquisition only and `dl.google.com` as the
   sole tooling host, request `https://dl.google.com/go/go1.27.5.linux-arm64.tar.gz`
   directly. Reserve exactly 67,208,130 bytes. Verify archive SHA-256
   `6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb`.
2. Continue offline with installation and reuse only. Unpack regular files
   under `go/` using Python's data filter in a non-root job without a checkout.
   An earlier probe rejected a directory entry; its install failed and the cache
   was cleared. The corrected probe skips SDK directories, not file checks.
   Both successful runs retained 15,674 files, 239,110,793 content bytes and
   239,826,580 encoded bytes with the same prefix SHA-256
   `d6e2b7a393dbd1ee533d7797f0bc92b42d8aec3087588300fe7dca076affb80c`.
   The archive and prefix together occupied 307,034,710 bytes in task storage.
3. Delete the archive. Continue with **reuse only** and start two fresh jobs.
   Both must identify `go1.27.5 linux/arm64`, compile a tiny local module and
   pass `TestDouble` under `go test -v -count=1 ./...` with separate empty
   caches, `GOTOOLCHAIN=local`, `CGO_ENABLED=0` and no network. Neither
   continuation reserved any acquisition bytes. Verify cleanup.

| Measurement | Cold run 1 | Cold run 2 |
| --- | ---: | ---: |
| Acquisition wall time | 11.074 s | 11.954 s |
| Install command / wall including transfer and sealing | 1.613 / 3.298 s | 1.589 / 3.237 s |
| Install scratch / cgroup peak sampled before sealing (bytes) | 350,654,464 / 395,616,256 | 350,654,464 / 395,915,264 |
| Concurrent pair wall time | 12.515 s | 12.216 s |
| Test command times (ms) | 10,613 / 10,602 | 10,412 / 10,351 |
| Test scratch per job after tests (bytes) | 345,403,392 | 345,403,392 |
| Test cgroup peaks sampled after tests (bytes) | 613,728,256 / 631,656,448 | 611,217,408 / 656,072,704 |
| Controller / broker peak RSS (KiB) | 61,632 / 17,504 | 61,452 / 16,232 |

To repeat with public access approved, use the [disposable setup](#repeat-with-public-access-approved)
with an **empty** workspace, not Harbor. Use the current matching broker and
application, no credentials and a fresh task home and database. Run:

```sh
docker exec "${SMAT_APP:-smat-app}" python -u -m probes.harness.go_scenario --allow-go-sdk
```

This executes third-party binaries. Remove the disposable setup after the
check. The 15-second curl deadline was unchanged: a slower connection could
fail before exhausting the byte allowance. No fallback to a connected shell.

## Buffered or streaming

**Keep one streaming path for binary payloads.** Compare the same pinned
MkDocs set and [Harbor render](#split-budgets-and-buffered-render) with cold
task stores, the same runner and two concurrent jobs. The buffered column is
`0ace963`. Both produced the same prefix SHA-256
`2727963b32caed5372b5d43055648cc05e66f934315a3bb8185ab97879f72d5b`,
the same page hash and identical site sizes. All four renders passed offline
with the downloads removed. No full Harbor pilot or live inference.

| MkDocs control | Buffered | Streaming |
| --- | ---: | ---: |
| Downloads / acquisition reservations (bytes) | 5,779,373 / 13,860,117 | 5,779,373 / 13,860,117 |
| Task payload before removing downloads (bytes) | 17,566,176 | 17,566,176 |
| Cold acquisition including inspections | 15.00 s | 7.18 s |
| Offline install command | 875 ms | 857 ms |
| Render pair wall time including overlap hold | 2.142 s | 2.157 s |
| Render scratch per job (bytes) | 15,147,008 | 15,147,008 |
| Larger render cgroup peak (bytes) | 40,198,144 | 39,919,616 |
| Controller process peak RSS (KiB) | 91,436 | 61,624 |
| Broker process peak RSS (KiB) | 41,792 | 15,340 |

Controller and broker peaks fell **32.6% and 63.3%** respectively. These are
Linux `ru_maxrss` readings for each Python process, not Docker, child processes,
filesystem cache or simultaneous machine-wide peaks. One run per method and
variable public network times do not establish a speedup. Streaming shifts
pressure to temporary storage; it does not shrink the guest's working set.

The SDK would have exceeded the buffered limits for downloads, run reservations,
installation inputs, expanded bytes, file count, encoded size, task storage,
scratch and test RAM. No oversized buffered SDK run was attempted. With
streaming, the Go controller and broker peaks stayed close to MkDocs despite
a roughly 20-fold larger saved prefix. Keep the same per-binary ceiling for
install inputs, one run allowance for acquisition and one task storage quota.
Keep expansion limits independent: compressed size does not predict installed
size or build memory. Neither ecosystem warrants its own transfer mode or
operator budget settings on this evidence.

**Outstanding:** test automatic dependency selection separately. These controls
supply pins and commands; they do not solve unavailable native libraries,
root-only installation, external Go modules or autonomous package discovery.
Freeze the independent fixtures and scoring before any live evaluation.

## Expiry and acquisition evidence

For the autonomous trials, keep objects until the stopped-run audit and
independent offline replay, then [expire the task's tooling](stage-11-launcher-skill.md#expire-retained-tools).
There is no clock-based collector. The [lifecycle tests](../../tests/test_bench.py)
exercise a staged write left by a crash, an orphaned completed object, duplicate
receipts for a single object, refusal while running and after continuation,
repeat purge and reintroduction of the same bytes. Released receipts retain
the hash for audit but cannot be selected. Staging is cleared under the store
lock; the removal count is for complete objects, not partial staging files.

For each live run distinguish requests rejected **before** a job (e.g.
`ORIGIN_DENIED`, validation or job limits), accepted transfers that failed,
verified downloads, offline installation and actual command use. The
[transport](../../smat/sources.py) reports fixed failure categories including
redirects, byte limits, HTTP failures and unsupported media without echoing
remote text. Successful payload size, reserved bytes and network traffic are
not interchangeable. A missing job is not evidence of a network attempt.

## Node and npm control

Before the [technology comparison](stage-11-4-technology-selection.md#controlled-comparison),
`99399b3` added three exact tooling destinations. Public HEAD checks on
2027-01-01 UTC found direct HTTP 200 for Node and the npm tarball. The
[Playwright ARM64 Chromium 1148 archive](https://cdn.playwright.dev/dbazure/download/playwright/builds/chromium/1148/chromium-linux-arm64.zip)
returned 307 to `playwright.download.prss.microsoft.com` at the same path;
the target advertised 173,102,352 bytes (HTTP 200). **No browser download**:
this alone exceeded the then-current 128 MiB, independently of any OS dependencies. This was
route observation, not a successful live redirect through SMAT. No wildcard,
Azure account, fallback mirror or signed URL grant. [Offline transport tests](../../tests/test_acquisition.py)
cover screened hops and refusals. Document and metadata requests still
reject redirects. See [operator changes](stage-11-launcher-skill.md#grant-task-local-tooling).

**Opt-in public reads, no inference.** With a disposable application home,
empty `/work`, test DB and attached stock ARM64 runner, run
`python -m probes.harness.node_scenario --allow-node-npm` in the probe image.
The [script](../../probes/harness/node_scenario.py) supplies the exact official
Node v24.19.0 archive pin from `SHASUMS256.txt` (a text file, **not** discoverable
via the JSON tool), then selects `playwright-core` 1.49.1 from npm version
metadata using `inspect_metadata`. The registry SHA-512 integrity string
is checked against a separate fixture pin. Matching registry data does not
establish publisher identity. An initial image permission error prevented
probe import; rebuilt with readable sources before the cold control.

| Cold control | Bytes | Result |
| --- | ---: | --- |
| Node Linux ARM64 tar.xz | 30,553,480 | SHA-256 matched |
| Registry metadata | 2,544 | Exact tarball and integrity found |
| npm tarball | 2,020,113 | SHA-512 matched, identical request served from verified cache |
| Installed environment | 142,277,533 | SHA-256 `0bb143e703d12531366bf3139a86827a1c9ddb1a0ae105b33698c932abb6bca7` |

Nine jobs reserved 41,563,528 acquisition bytes including the cache hit.
Offline npm 11.17.0 installed **one** local tarball, no scripts or executable
links. Two fresh jobs after input removal reported Node v24.19.0, npm 11.17.0
and Playwright Core CLI 1.49.1. Cache cleanup passed. This demonstrates
real package installation via explicit entry points, not `npm ci`, automatic
resolution, native modules, browser launch or autonomous upstream discovery.

## Large tooling control

**After A/A2/B/C**, raise the fixed ceilings without changing the stock
image, network grants, pin checks, non-root execution or concurrency. The
173,102,352-byte Chromium archive [observed above](#node-and-npm-control)
would fit the new binary budget. Two npm project documents also exceeded
[the previous metadata limit](stage-11-4-selection-results.md#c--node-present-python-chosen-before-the-first-result-read).
Neither finding proves that a size refusal caused the original choice of
Kaleido. Apply the same limits to browsers, SDKs and other distributions.

| Resource | During Sitekeep controls | Now |
| --- | ---: | ---: |
| Pinned request or combined installation inputs | 128 MiB | 512 MiB |
| Default binary reservation if omitted | 9 MiB | 16 MiB |
| Registry JSON / combined inspection | 512 KiB / 9 MiB | 4 MiB / 32 MiB |
| Reservations per run, including retries and hits | 256 MiB | 2 GiB |
| Retained task objects including staging | 512 MiB | 4 GiB |
| Installed payload / regular files | 320 MiB / 32,768 | 1 GiB / 65,536 |
| Scratch / RAM per install or reuse job | 768 MiB / 1 GiB | 2 GiB / 3 GiB |
| Binary deadline across hops | 120 s | 300 s |
| Environment setup or sealing, each | 45 s | 90 s |

Inputs and expanded files can coexist on scratch. The store can retain two
maximum input sets and two maximum environments including record overhead.
The attachment bound is derived (1,090,977,813 bytes), not a new knob. The
broker now accepts ten-digit lengths up to that bound; two installations
can temporarily stage 3.0321 GiB of payload on the host in addition to task
storage. See [operator sizing](stage-11-launcher-skill.md#grant-task-local-tooling).
The 32 inputs per install, 128 jobs, two active slots and serialized task
acquisitions were unchanged here. [Stage 11.4.1](stage-11-4-1-javascript.md)
subsequently increased the installation count to 128. Registry JSON is still buffered for validation;
inspection output, inventory pages and document lookup did not grow.

**Offline boundary test.** In a disposable probe application with empty
`/work`, disk-backed private home, test DB and matching stock runner broker,
run `python -m probes.harness.large_tooling_scenario --allow-large-fixture`.
The [control](../../probes/harness/large_tooling_scenario.py) substitutes a
synthetic HTTP response stream, not a published browser. A scripted peer
acquired exactly 536,870,912 SHA-256-pinned bytes. A non-root offline job
concatenated two copies into one ordinary file. Sealing, transfer and storage
produced a 1,073,741,858-byte object (1 GiB plus 34 bytes of framing); the
install job took 7.977 s wall. After input deletion, **two fresh jobs**
verified the expanded SHA-256 in 7.494 s wall for the pair. Repeating with
the fixture-only `.invalid` host and an explicit purge assertion took 5.718 s
and 5.682 s respectively. Both purges removed the sole remaining object. This exercises the controller, database, Docker
relay and runner, not HTTPS throughput, browser pin discovery, extraction,
[OS libraries](stage-11-4-technology-selection.md#browser-prerequisites-are-a-separate-variable)
or a successful browser launch.
