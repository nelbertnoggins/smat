# Stage 11.4 — Offline installation and reuse control

**Scripted checkpoints only.** A real Python installer produced a small working
CLI in the unchanged offline runner. Two new containers ran the installed CLI
without the wheel or another install. The [peer control](#peer-tools-and-broker) now exercises the actual MCP tools.
Neither is an autonomous trial or evidence that MkDocs or Go works. See the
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
actual mount before live use. No pilot changes, rendering or evaluation yet.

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
job. This was **not run**; there was no local wheel. It is not a substitute for
a peer identifying the dependency and acquiring it from scratch.

## Peer tools and broker

The [launcher grants](stage-11-launcher-skill.md#grant-task-local-tooling) now
reach the controller, peer schemas and [job queue](../../smat/jobs.py).
Existing workbenches migrate with no tooling permissions. The controls below
use **scripted choices and fixture HTTP responses**, not live inference,
public DNS or a registry. They check the connections, not the team's ability
to choose or discover a suitable package.

1. `acquire` with `metadata=true` requests bounded registry JSON. Read it with
   `inventory(metadata=JOB_ID, offset=…)` in 8,192-character untrusted pages.
   It cannot be selected as an installation input. For distributions, request
   the exact public HTTPS URL, SHA-256 and preferably the expected `max_bytes`.
   No redirects, queries or credentials. A registry-provided hash checks
   consistency, not independent publisher authenticity.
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

### Limits and remaining gates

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
- The network path is buffered, not a streaming SDK transfer. Measure resource
  needs before increasing limits. Test real registry behavior and autonomous
  candidate selection separately; no resolver or privileged OS installation was
  added. The real PyYAML, Harbor and Go checks remain outstanding.
- Freeze independent coding fixtures and scoring before the proposed trials.
  **This checkpoint does not authorize public acquisition or live inference.**
