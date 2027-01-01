# Stage 11 — CLI and `/smat` skill

Use [`bin/smat`](../../bin/smat) on the Docker host. The task supervisor belongs
to the running application, not to `docker exec`, a Copilot chat or a terminal.
Closing a chat or interrupting `follow` doesn't cancel work. `down` **does**
interrupt the application. Workload and credential boundaries are those of
[Stage 8](stage-8-process-supervision.md): one trusted operator, one dedicated
home and database, no isolation between processes sharing a UID.

## Start a disposable, offline example

From a trusted SMAT checkout with Python 3.12, Docker (Linux containers,
cgroup v2) and Git, build the image and set up the launcher. The build downloads
packages. The example uses an **internal** network and needs no model account.
Use a fresh directory, not your home, a parent of your home or a signed-in home.

```sh
python3 -m probes.harness.build
export PATH="$PWD/bin:$PATH"
export SMAT_HOME="$HOME/.smat-demo" SMAT_WORK="$HOME/smat-example"
mkdir -m 700 "$SMAT_HOME"
mkdir -m 755 "$SMAT_WORK"
smat init
```

The image runs as UID:GID 10001:10001. On native Linux, arrange ownership of
the **new** 0700 home for that UID and allow read/traverse access to the task
mount. Do not make credentials world-readable. Docker Desktop can map these
IDs automatically. `/smat-home` must permit native modules. `init` is offline
and creates a marker, not a login. For an existing trusted, dedicated SMAT
home from Stage 7 only, stop its previous container and explicitly use
`smat init --adopt-dedicated-home` instead. This adds the marker without
moving or rewriting account data. No custom provider or MCP overrides.

```sh
export SMAT_NETWORK=smat-example SMAT_DB_HOST=smat-mysql
export SMAT_DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
docker network create --internal "$SMAT_NETWORK"
MYSQL_PASSWORD="$SMAT_DB_PASSWORD" docker run -d --name smat-mysql \
  --network "$SMAT_NETWORK" -e MYSQL_RANDOM_ROOT_PASSWORD=yes \
  -e MYSQL_USER=smat -e MYSQL_DATABASE=smat -e MYSQL_PASSWORD \
  -v smat-example-db:/var/lib/mysql mysql:8.4
until docker exec smat-mysql mysqladmin ping -h127.0.0.1 --silent; do sleep 1; done
smat up
```

For persistent use, supply a dedicated private MySQL companion and retain the
password securely. Docker administrators can inspect the app and database
environments. Never publish database ports. Optional overrides: `SMAT_DB_USER`,
`SMAT_DB_NAME`, `SMAT_DB_PORT`, `SMAT_IMAGE` (default `smat-harness-probe:1.0.129`,
resolved to an immutable local ID), `SMAT_APP` (default `smat-app`). `up` runs
migrations through 016. Finish existing runs using their original image and
back up the database before upgrading. Migration 011 removes the old separate
scope and constraints columns, retaining each goal and publication policy.
Migration 013 records destination filters for each workbench; existing runs
keep their original lookup permission. Migration 014 adds tooling receipts
and starts existing workbenches with no tooling grants. Migration 015 records
denied hostnames. Migration 016 stores the experimental bridge ID only for
explicitly authorized runs; it grants no network access to existing runs.
Older process runs aren't resumable on a different image.

`up` mounts only the selected directories and a temporary filesystem. `/work`
is read-only unless `SMAT_WORK_RW=1` at startup. [Report output](stage-9-task-workspaces.md)
also requires `--allow-output` on that run. A nested Docker client may set
`SMAT_BIND_ROOT=/local/dedicated/root=/daemon/dedicated/root` to translate
both directory paths; use a trusted mapping to the **same** disk. Never pass a
Docker socket, your host home, host login variables or agent sockets to the app.

### Set application limits on the host

Set any of these environment variables **before** `smat init` or `smat up`.
They apply to the whole application container, not each peer. Use positive
whole numbers without units. Docker may impose stricter host limits.

| Variable | Default | Accepted range |
| --- | ---: | ---: |
| `SMAT_APP_CPUS` | 2 | 1–1024 |
| `SMAT_APP_MEMORY_GIB` | 2 | 1–1024 GiB |
| `SMAT_APP_PIDS` | 256 | 1–4194304 tasks (including threads) |

`up` reports cgroup v2 limits as CPUs, bytes and tasks. Check them before
starting a run. Changing the environment does not resize a running container;
finish work before `down` and `up`. These settings do not select team size,
change the database, or raise the separate runner's two-job limit. Only
`initial` starts peers. Recruitment still requires an explicit peer request.

`SMAT_APP_PIDS` does not set the build/test budget. Each disposable runner
job has a separate 4,096-task ceiling, counting threads. Inspect `pids` in
`job` or the [exported job receipts](stage-11-4-2-preflight.md#measuring-job-pid-usage)
for the measured limit, peak and denied task creations. A missing counter is
unknown, not zero.

## Configure launcher defaults

After `init`, optionally create `$SMAT_HOME/config.toml` (inside the app:
`/smat-home/config.toml`). Use a regular file readable by UID 10001. The
launcher never reads settings from `/work`. For the offline example:

```toml
provider = "scripted"
access = "review"
approval = "never"
layout = "shared"
execution = "none"
network = "offline"
seconds = 120
initial = 1
concurrent = 2
cumulative = 3
```

Except for `provider`, these are the built-in defaults for `start`, `continue`
and tasks launched by `chat`. Without a configured provider, pass `--provider`
to `start` and `continue`. A chat always uses Copilot and needs a model. CLI
options override the corresponding file keys for that launch only, including
`smat chat --access review`. Unknown keys and invalid settings stop submission.
Changes apply to new launches, not to already running teams, open chats or
recovery. Keep credentials, source URLs and output grants out of this file.
The low-level foreground `run` command does not use launcher defaults.

- `initial` starts that many equal peers. `concurrent` limits simultaneous
  workers. `cumulative` counts **all** admissions, including the initial team
  and peers that later retire. Require `1 ≤ initial ≤ concurrent ≤ cumulative ≤ 100`.
  By default one peer can recruit a second, then a third once a slot frees up.
  Set all three to 1 for solo testing. `seconds` is a wall-clock limit (1–3,600),
  not an inference budget.
- `access = "review"` permits reading and task reports, not repository edits.
  `edit` enables [local Git work](stage-9-task-workspaces.md#git-workflow),
  not edits to the source checkout. GitHub PR snapshots are always review-only;
  if your default is `edit`, pass `--access review` for them.
- [Stage 11.1](stage-11-1-autonomous-workspaces.md) adds `--layout shared|mine`,
  `--execution none|isolated` and `--network offline|public`. Start `smat runner`
  separately to use isolated jobs. Review permits disposable tests only when
  execution is also granted. Public lookup alone never connects shells.
  The [experimental bridge](stage-11-4-2-native-dependencies.md#launching-the-experimental-profile)
  is a separate opt-in for synthetic trials only, unavailable in chat or TOML.
- `approval = "never"` disables remote publication proposals, not local drafts. `manual` permits only
  [the separate review and approval procedure](stage-10-github-workflows.md).
  Neither authorizes an automatic push or PR. Task text cannot override access,
  limits or publication policy.

### Limit peer destinations

Destination filters **restrict permissions; they never grant them**. The
launcher still defaults to `network = "offline"`. `network = "public"` grants
only small document lookups. Without a document filter that existing opt-in
continues to allow any screened public HTTPS host. Tooling and resource
filters default to `recommended`. Tooling needs a [separate grant](#grant-task-local-tooling);
resource downloads are not enabled.

For example, add these tables **after** top-level settings in the trusted
`config.toml`. Set top-level `network = "public"` separately if desired.

```toml
[acquisition.documents]
policy = "custom"
allow = ["docs.python.org", "docs.github.com"]

[acquisition.tooling]
policy = "extended"
allow = ["packages.example.org"]
deny = ["registry.npmjs.org"]

[acquisition.resources]
policy = "recommended"
```

| `policy` | Permitted host names before `deny` |
| --- | --- |
| `offline` | None. Takes no lists. Suppresses `lookup` for documents. |
| `recommended` | [SMAT's versioned set](../../smat/acquisition.py) for this operation. |
| `extended` | Recommended set plus a required, nonempty `allow` list. |
| `custom` | Only a required, nonempty `allow` list. |
| `public` | Any screened public HTTPS host. Not an unrestricted network. |

Use exact ASCII DNS names without wildcards, ports, paths or trailing dots.
Case does not matter. Subdomains need their own entries. Each list accepts up to
64 names. `deny` always wins. A denied lookup returns `ORIGIN_DENIED` before DNS
and records that outcome in run events. The filter never relaxes address checks,
TLS verification, the lookup redirect ban or the 65,536-byte lookup limit. Allowed hosts
can still serve untrusted content or receive sensitive paths; do not put private
information in requests. Ordinary jobs have no outbound route, including during mediated installs.

`--acquisition '{"documents":{"policy":"recommended"}}'` on `start`, `continue`,
`chat` or process `run` **replaces the entire filter configuration** for that
launch. Omitted sections return to their defaults. Chats pin the settings at
startup; recovery uses the stored run settings. Continuations are new launches.
Inspect `workbench.acquisition` and `workbench.destinations` in `smat summary`;
`null` destinations means public subject to `deny`, not an active grant. Check
`network` and `tooling` too. Operator `--web` snapshots, GitHub and provider access are separate
from peer requests; these filters are **not** a host or container firewall.

### Grant task-local tooling

**All three grants default to false.** `--network` controls document lookup,
not tooling. **`acquire = true` permits outbound HTTPS even with `--network
offline`.** To prohibit all peer-selected external requests, disable both
lookup and acquisition and do not enable the experimental bridge. Never put credentials, private package names or task
content in public URLs. A permitted host and a matching digest do not establish
that the publisher or code is trustworthy.

| `[tooling]` key | Additional authority |
| --- | --- |
| `acquire` | Queue a screened HTTPS request for registry JSON or a SHA-256- or SHA-512-pinned distribution. Requires a non-offline tooling filter. No runner needed. |
| `install` | Run an installer against selected distribution receipts in a clean offline job without a checkout. Requires `execution = "isolated"`. |
| `reuse` | Select an installed environment for an offline `execute` job, including in the same run. With `install`, may also select retained distributions from earlier runs of this task. Requires `execution = "isolated"`. |

For a distribution supply **one** pin: `sha256` (64 lowercase hex digits) or
`integrity` (one canonical `sha512-` plus padded standard Base64, as in npm
`dist.integrity`). Objects still use SHA-256 IDs. Only distributions may
follow redirects: at most three, with the same deadline and body-byte budget
(including intermediate bodies). Every target must independently pass the
same tooling policy, public address and HTTPS checks. No query strings,
credentials or signed links. Successful receipts record redirect status and
host, not the Location path. JSON and document reads never follow redirects.

The recommended set now includes `nodejs.org`, `cdn.playwright.dev` and
`playwright.download.prss.microsoft.com`. Review `deny` or select `custom`
before enabling acquisition if these destinations are inappropriate. A
[successful npm control](stage-11-4-preflight.md#node-and-npm-control) does
not imply that a browser binary fits the budget or can run in the image.

For example, to permit only PyPI tooling and no document lookup, use these
settings in the trusted launcher configuration (not a project file). These
are standing grants for **all** launches using those defaults, including
review tasks. Prefer the per-launch override for an experiment.

```toml
execution = "isolated"
network = "offline"

[tooling]
acquire = true
install = true
reuse = true

[acquisition.tooling]
policy = "custom"
allow = ["pypi.org", "files.pythonhosted.org"]
```

`--tooling` replaces **all three** grants on `start`, `continue`, `chat` or
process `run`. Pin the same operator settings for a chat; recovery uses the
saved run grants. A continuation gets fresh settings, not the previous grants.
For example, with the runner started separately and a provider configured:

```sh
smat continue --continue-from RUN_ID --network offline --execution isolated \
  --tooling '{"reuse":true}' 'Repeat the tests using the installed environment.'
```

Use `--tooling '{}'` to clear all tooling grants. Inspect `workbench.tooling`,
`workbench.destinations` and `workbench.jobs` in `smat summary`. Acquisition,
metadata inspection and installation are asynchronous jobs, not evidence
of a tested tree. Use the execution receipt to check the selected environment,
tree and exit status.

With **both** `acquire` and isolated execution, `inspect_metadata` can filter
one or more current-run registry JSON receipts in an offline shell job. It
does not require `install` or `reuse`. The command sees only the selected
inputs and base runner, with no checkout, capture or retained environment.
Treat inputs and output as untrusted. This is arbitrary command execution,
not a restricted query language. Withhold isolated execution to keep
metadata access to [inventory pages](stage-11-4-preflight.md#peer-tools-and-broker).

[Wheels and SDKs](stage-11-4-preflight.md#buffered-or-streaming) use the same
streaming path. These [post-Sitekeep ceilings](stage-11-4-preflight.md#large-tooling-control) are fixed, not new settings:

- **Acquisition:** 512 MiB per binary and per combined install input set
  (up to 128 distributions). Scoped package URLs may contain `@` in the path,
  never in the authority.
  Set `max_bytes` to cover the distribution and any redirect bodies; the
  default is 16 MiB. This is not an automatic 512 MiB reservation.
  Registry JSON is capped at 4 MiB per request and 32 MiB per inspection
  (up to 32 files). Each accepted
  request reserves its maximum against 2 GiB/run, even on failure or cache hit.
  For acquisitions, `seconds` records the transfer deadline (300 s for
  binaries, 15 s for JSON), not elapsed time. The connection limit is 10 s;
  sustained speed below 1 KiB/s for 15 s aborts a transfer. Two acquisitions
  can occupy both slots, but only one downloads at a time per task. Waiting
  for the task storage lock counts against the run, not the transfer deadline.
  A policy refusal records the normalized hostname in the operator database
  (`denied_origins`), not the path, peer reply or export. Treat it as private.
- **Storage:** 4 GiB of task objects including partial writes. Each installed
  environment may contain 1 GiB in 65,536 ordinary files. The serialized
  environment counts against storage, not a second download reservation.
- **Execution:** installation and jobs selecting an environment each allow
  2 GiB of scratch within 3 GiB RAM, with up to 90 s each for environment
  setup and sealing, separate from the command (up to 300 s). Other jobs
  retain 192/512 MiB. Two full installations can use 6 GiB RAM in total and
  just over 3 GiB of additional private temporary storage on the
  **broker host**. Allow space for filesystem overhead. These are caps, not reserved
  capacity. Budget separately for peers, app, database and Docker; on a
  12 GiB engine avoid planning for six busy peers and two maximum-size
  jobs at once. Use a disk-backed task home and broker temporary directory.
  Jobs share the two active slots and 128 total jobs per run with
  ordinary commands. Each acquisition counts separately, so a cold task
  cannot acquire 128 distinct distributions and still install them in one run.
  `BUSY` means wait for a slot
  and make a new request; `LIMIT` is not a transient slot refusal.

A completion notification can summarize up to 16 consecutive results for
one peer, including nonzero exits. Read `job` by ID for full details. A
confirmed terminal read removes only that peer’s pending, unclaimed notice.
Listing jobs, polling active jobs and losing a tool response do not consume it.
Claimed batches remain stable on recovery. Receipts remain available.

No root installs, general networked `pip`,
private registry credentials or automatic package discovery. Rebuild the
application and restart the matching host broker together when upgrading; the
binary transfer protocol changed, not the runner image.

### Expire retained tools

Objects persist in the private task home until explicitly removed. Save the
receipts and finish any offline replay first. With the same workspace mounted,
use `smat purge-tools LATEST_STOPPED_RUN_ID` to expire **all** acquisitions
and installed environments in the task, including earlier runs. This cannot
be undone. It returns counts of removed objects and bytes; a second call
should report zero. It does not erase job receipts, command output, repository
content or copies made by the team. A later continuation must acquire or
install again under its own grants. There is no automatic age-based expiry.

The command rejects active and superseded runs. It marks receipts `released`
before deleting files. If interrupted, repeat after checking the latest run;
the supervisor also removes unreferenced objects when it binds to the task.

## Give a team a decision, then continue

```sh
smat start --provider scripted-decision --seconds 300 'Produce an example report without using the network.'
smat list                       # latest 30 task/run pairs; recover a lost ID
smat follow RUN_ID              # JSON on change; Ctrl-C detaches
smat summary RUN_ID             # current result, including unanswered questions
smat pause RUN_ID               # pause, not a deadline extension
smat steer RUN_ID --question REPORT_ID --text 'Use Markdown'
smat resume RUN_ID
smat follow RUN_ID              # wait for state=stopped
smat continue --continue-from RUN_ID --provider scripted 'Check the example.'
```

Replace the IDs with the returned **run** ID and the question's `report_id`.
The two scripted providers demonstrate the lifecycle, not real problem solving.
Give the team one task description, including any requirements. Leave planning,
recruitment and verification choices to the team. Do not put secrets in arguments.

- A peer's `report` tool records a verification statement or asks a question.
  An active peer's unanswered question prevents normal idle completion. Other
  peers can continue; deadlines still apply. A stopped run can still show
  `decision_required`. Use `continue` with the decision in the new task description.
- `steer` without `--question` queues guidance for current peers. An answer
  targets the asker once. It doesn't wake a sleeping peer, grant permission,
  change limits or interrupt an in-flight turn. Paused teams deliver on resume.
- `summary` distinguishes state and outcome, shows artifact versions and the
  integrated revision, peer-reported verification (not independent testing),
  questions and confirmed publication URLs. `turn_complete` is **not** a quality
  verdict. `status` and `export` give more detail. `stop RUN_ID` ends a run.
- `continue` starts a fresh team on the latest stopped run. To resume an
  interrupted run with its existing peers instead, restore the original image,
  mounts and database, `smat up`, then use `smat recover RUN_ID --provider ...`
  in a dedicated foreground terminal. For live runs, repeat the original
  `--model` and, if specified, `--effort`.
  `resume` in another terminal if paused. Use `summary` to inspect foreground
  work. The service never silently restarts inference. If submission disconnects
  before an ID arrives, inspect `list` and `status` before doing anything else.

## Use Copilot and the installed skill

For live access use a dedicated Docker network **with** permitted outbound
connectivity instead of the offline example, a trusted private home and a
private terminal. Each login uses the installed CLI inside the app. Neither
is performed by `init` or `up`. Device sign-in can store unencrypted credentials
in the home. `smat shell` is a trusted operator shell, **not** a peer tool.

```sh
smat login copilot
smat login github        # only needed for GitHub operations
```

After verifying the account, [pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing)
and permission to spend, replace the offline provider line with these settings
using an exact enabled Copilot model ID for your account:

```toml
provider = "copilot-login"
model = "gpt-6.2-sol"
effort = "high"  # optional; omit to use the model default
```

```sh
smat start 'Review the repository and suggest improvements.'
smat start --access edit 'Fix the failing parser without adding dependencies.'
smat chat --access review
```

You can also specify `--provider copilot-login --model MODEL` per launch
(`--model MODEL` for `chat`). `--effort LEVEL` overrides the configured
reasoning effort. Supported levels depend on the selected model. SMAT passes
the model and any requested effort to Copilot explicitly. Workers check ACP
for the selected, enabled model and requested effort before prompting, including
on session reload. A mismatch stops launch; there is no automatic fallback.
Scripted launches ignore live defaults. Chat and every recruited worker may
incur token charges. SMAT does not enforce a spending cap. Closing the chat
does not end paid work.

In this chat, for example:

```text
/smat Summarize the README and cite sections.
/smat Inspect run RUN_ID. List any questions and checks.
```

After the first run stops, open another `smat chat`:

```text
/smat Continue RUN_ID. Clarify the setup steps in the previous report.
```

[The installed skill](../../skills/smat/SKILL.md) runs from `/opt/smat`, not
from the task checkout. The launcher advertises the skill loader and only
`smat-submit` and `smat-inspect`. The latter reads a summary by ID. The former
invokes the same CLI with one `goal` and optional `previous_run`. The operator's
launch settings, not the model, determine access and limits. No transcript field,
peer sessions, shell, sign-in or approval commands. Use the CLI for steering,
web and GitHub inputs, output grants and approvals. Check the submitted
fields: a model can still copy text into them. Keep sensitive material out of
launcher chats. The submission guard is per MCP process, not a durable retry key.

`smat down` removes only the labeled app. It does not delete the home, work,
MySQL container, database volume or network. For the disposable example only,
after stopping all tasks, remove the separate resources with `docker rm -f
smat-mysql`, `docker volume rm smat-example-db` and `docker network rm
smat-example`. Protect or dispose of the two directories separately.

## Reproduce the exit check

```sh
python3 -m probes.harness.build
python3 -m probes.harness.process_test --launcher
```

The probe uses a new temporary bind directory (under the optional translated
root), not `SMAT_HOME` or `SMAT_WORK`. Use a host with UID mapping as above.
Two actual pinned Copilot CLI invocations use an offline scripted model and
an internal MySQL network. The first loads the skill, submits and exits; the
host CLI finds the same task, pauses, answers, resumes and follows it. A new
chat continues with a different team and the same artifact. The check also
covers defaults, per-run overrides, nonempty-home refusal and explicit adoption. No live logins, GitHub
writes or subscription inference are part of this test.
