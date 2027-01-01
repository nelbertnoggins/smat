# Stage 1: single-worker runs

These instructions cover the single-worker defaults. See [Stage 2](stage-2-equal-peers.md) for multi-member runs.
The default provider scripts a board round trip, not a solution to your goal. Neither
that check nor a successful turn means the repository task was solved.

## Start a disposable database

From the repository root on Linux, use Python 3.12, Git and MySQL 8.4/InnoDB.
The example uses a local Docker engine, a random password and an ephemeral database.
Use a dedicated database: the integration tests create durable runs.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export SMAT_DB_PASSWORD=$(python -c 'import secrets; print(secrets.token_hex(24))')
docker run -d --name smat-mysql --rm -p 127.0.0.1:3306:3306 \
  -e MYSQL_RANDOM_ROOT_PASSWORD=yes -e MYSQL_DATABASE=smat -e MYSQL_USER=smat \
  -e MYSQL_PASSWORD="$SMAT_DB_PASSWORD" mysql:8.4
# Wait for the MySQL server to accept connections on port 3306.
python -m smat migrate
python -m smat run --goal 'Check the board' > /tmp/smat-result.json
```

Alternatively set `SMAT_DB_HOST` (default `127.0.0.1`), `SMAT_DB_PORT` (`3306`),
`SMAT_DB_NAME` and `SMAT_DB_USER` (both `smat`) and `SMAT_DB_PASSWORD`.
Run `migrate` before first use and on upgrades. It takes a database lock, checks
applied migration hashes and skips unchanged files. Don't edit applied files.

The default `fake` runtime exercises the FastAPI member routes, gateway, real
transactions and export without a container, model, or checkout. Expect
`answer: SMAT_BOARD_OK`, one `FACT`, three admitted model requests and
`state: stopped`. The run ID prints to stderr; stdout is the JSON export.

## Run the pinned Copilot CLI offline

Install Node.js 24 on the host (native TypeScript support), Docker and `tar`.
The worker build reuses the [probe's verified CLI package](../../probes/copilot/README.md)
and installs Git. Building needs network access. Runs use the local image by ID;
rebuild when changing the worker. Keep both images local.

```sh
python -m probes.copilot.build
docker build -t smat-worker:1.0.129 smat/worker
python -m smat run --runtime copilot --repo . --goal 'Check the board'
```

- Supply a **trusted local Git repository** with a committed HEAD. The supervisor
  copies a depth-one bare clone, strips the host origin, clones it in the worker's
  private volume and verifies HEAD. No host source mount, uncommitted files, host
  Copilot home, database connection or Docker socket is passed into the worker.
- A non-root, network-disabled container runs the CLI, a loopback relay and the
  SMAT MCP tools including `post` / `search`. The host TypeScript dispatcher uses ACP over Docker
  exec. Only after `session/new` and lease activation does it submit the goal.
- A separate Docker stdio channel carries only the permitted worker routes.
  The host attaches the lease to the channel and calls FastAPI in-process via ASGI;
  no server port is published. The gateway accepts only text chat completions
  for `gpt-4.1`, the SMAT tool set, ≤128 KiB requests and ≤512 requested output
  tokens. The configured CLI prompt limit is 32,768 tokens. `--seconds` defaults
  to 120 (1–300); `--max-calls` defaults to 8 (1–100). Attempts count before
  provider I/O, including failures. The first over-limit request fences the run.
- The scripted provider asks the real CLI to post, searches by the returned ID,
  and checks the result before emitting `SMAT_BOARD_OK`. No paid inference occurs.
  `--provider openai` explicitly opts into **paid external inference** using the
  host's `OPENAI_API_KEY`. It sends model inputs to OpenAI and is tested only with
  a mock HTTP transport. Use only approved data. See [Stage 5 budget rules](stage-5-runtime-hardening.md#usage-and-budget)
  for token and modeled cost limits. No live provider is needed for any test.

## Inspect and stop

Use the printed ID with the same database settings, in a second shell for a live run:

```sh
python -m smat status RUN_ID
python -m smat events RUN_ID
python -m smat stop RUN_ID
python -m smat export RUN_ID > /tmp/smat-export.json
```

`stop` commits `stopping`, revokes the lease and closes open claims before the
foreground supervisor removes the container and volume and confirms `stopped`.
A completed turn also stops automatically. Other stop reasons include `operator`,
`deadline`, `model_limit` and `worker_failed`. `run` exits nonzero for an interrupted
turn. Export includes the goal, answer, current visible notes, identifiers, model
call count and event timeline, not secrets, raw prompts, history or a workspace
archive. **Treat the database and exports as private.**

For interrupted runs use [Stage 5 recovery](stage-5-runtime-hardening.md#interrupted-supervisor)
before considering manual cleanup. Do not remove worker volumes or receipts
while recovery is needed. The current supervisor archives active and waiting
workspaces on stop as well as on retirement.

## Release checks

```sh
# MySQL tests, fake runtime and deterministic clock; add the real CLI check:
SMAT_TEST_MYSQL=1 SMAT_TEST_COPILOT=1 python -m unittest discover -s tests -v
node --test tests/*.test.mts
```

Omit `SMAT_TEST_COPILOT` for database-only integration tests. Without
`SMAT_TEST_MYSQL` the integration tests skip. The suite covers invalid and
cross-run calls, epoch changes, deadline expiry, competing model requests,
idempotent posts, scoped pagination, shutdown ordering and cleanup failures.

When finished with the **disposable** example, `docker stop smat-mysql` removes
its database. Export any results you want to keep first.

For short automated tests, add `--tmpfs /var/lib/mysql:rw,nosuid,nodev,size=1g`
to the disposable `docker run` above to avoid creating an anonymous data
volume. Keep `--rm` and register cleanup immediately after creation in the
same test script, for example `trap 'docker rm -fv "$test_db_id"' EXIT` with
`test_db_id` set from the successful `docker run -d` output. This uses RAM
and loses the database on stop. Never apply it to a persistent service.
