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
migrations through 010. Finish existing runs using their original image before
upgrading. Older process runs aren't resumable on a different image.

`up` mounts only the selected directories and a temporary filesystem. `/work`
is read-only unless `SMAT_WORK_RW=1` at startup. [Report output](stage-9-task-workspaces.md)
also requires `--allow-output` on that run. A nested Docker client may set
`SMAT_BIND_ROOT=/local/dedicated/root=/daemon/dedicated/root` to translate
both directory paths; use a trusted mapping to the **same** disk. Never pass a
Docker socket, your host home, host login variables or agent sockets to the app.

## Give a team a decision, then continue

```sh
smat start --provider scripted-decision --seconds 600 \
  --goal 'Produce an example report' --scope 'Local reports' \
  --constraints 'No network' --approval never
smat list                       # latest 30 task/run pairs; recover a lost ID
smat follow RUN_ID              # JSON on change; Ctrl-C detaches
smat summary RUN_ID             # current result, including unanswered questions
smat pause RUN_ID               # pause, not a deadline extension
smat steer RUN_ID --question REPORT_ID --text 'Use Markdown'
smat resume RUN_ID
smat follow RUN_ID              # wait for state=stopped
smat continue --continue-from RUN_ID --provider scripted \
  --goal 'Check the example' --scope 'Local reports' \
  --constraints 'No network' --approval never
```

Replace the IDs with the returned **run** ID and the question's `report_id`.
The two scripted providers demonstrate the lifecycle, not real problem solving.
`start` and `continue` require a provider and brief. Default: one worker, 120
seconds, review access. Increase `--concurrent` and `--cumulative` to permit
recruitment. Scope and constraints are instructions, **not** sandbox policy.
`never` forbids GitHub publication proposals for this run; `manual` only permits
[the separate review and approval procedure](stage-10-github-workflows.md).
Neither grants edit access. Request `--access edit` separately at submission for
local Git or issue work. PRs remain read-only. Do not put secrets in arguments.

- A peer's `report` tool records a verification statement or asks a question.
  An active peer's unanswered question prevents normal idle completion. Other
  peers can continue; deadlines still apply. A stopped run can still show
  `decision_required`. Use `continue` with the decision in a fresh brief then.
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
  in a dedicated foreground terminal, with the original model and rate if live.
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
# After checking account, pricing and access, and authorizing spend:
smat chat --model gpt-6-luna --confirm-rate "$VERIFIED_RATE"
```

`VERIFIED_RATE` must be the displayed multiplier including `x`. The other
supported selection is `mai-code-2-flash`. For a live CLI task use
`--provider copilot-login --model ... --confirm-rate ...` with `start`.
The interactive chat itself can incur charges. The specified multiplier is
passed to the worker profile for checking at ACP startup, **not** a verified
chat price or a budget cap. Closing the chat does not end paid work.

In this chat, for example:

```text
/smat Goal: summarize the README. Scope: README.md only. Constraints: cite sections, no edits. Approval: never.
/smat Inspect run RUN_ID. List any questions and checks.
```

After the first run stops, open another `smat chat`:

```text
/smat Continue RUN_ID. Goal: clarify setup. Scope: previous report. Constraints: no edits. Approval: never.
```

[The installed skill](../../skills/smat/SKILL.md) runs from `/opt/smat`, not
from the task checkout. The launcher advertises the skill loader and only
`smat-submit` and `smat-inspect`. The latter reads a summary by ID. The former
invokes the same CLI with an explicit brief, optional `previous_run`, review
access, no external publication, and limits of two concurrent and three total
peers. No transcript field, peer sessions, shell, sign-in or approval commands.
Use the CLI for steering and any other permissions. Check the actual submitted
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
covers nonempty-home refusal and explicit adoption. No live logins, GitHub
writes or subscription inference are part of this test.
