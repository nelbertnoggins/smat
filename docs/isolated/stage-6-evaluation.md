# Stage 6: evaluating a team

This is a **protocol and artifact evaluation**. The default uses actual Copilot CLI
sessions and a local scripted model, including prewritten answers. It tests whether
peers can publish, integrate, check and retain work under each policy. It cannot
measure a language model's problem-solving ability, establish a winning policy
or reproduce the paper's scale. See the [recorded runs](stage-6-evaluation-results.md).

## Reproduce

Use the [single-host setup](stage-1-single-worker.md) with MySQL 8.4, Python 3.12,
Node 24, Git, Docker and the local `smat-worker:1.0.129` image. No image rebuild
is needed from Stage 5. Finish prior runs, then migrate. Use **new** private
output directories outside both the project and the archive/receipt roots.

```sh
python -m smat migrate
# Opening demonstration, then 2 tasks × 4 conditions × 2 trials (16 runs):
python -m smat.evaluation /tmp/smat-demo --task parallel --variant smat --repeat 1
python -m smat.evaluation /tmp/smat-matrix

# Results, branch history and the one graded team solution:
cat /tmp/smat-demo/results.jsonl
git -C /tmp/smat-demo/parallel-smat-1 log --oneline integration
git -C /tmp/smat-demo/parallel-smat-1 show integration:solution.py
python -m smat events RUN_ID
```

Each trial gets a distinct run ID (stderr), database state, Git repository,
worker volumes and sessions. The first worker image ID is pinned for the matrix.
Each completed run appends a JSON line. Tool errors, limits and lifecycle failures
are separate from the test score: inspect `stop_reason`, `failed_transitions` and
the event log. Non-completion or a failed worker makes the matrix exit nonzero.
An infrastructure exception can interrupt a matrix; don't pool a partial matrix
with complete trials. Keep the database, logs, archives and results private.

**Paid option:** only `--provider openai --max-microusd N` uses `OPENAI_API_KEY`
and sends prompts and source to the external provider. `N` is a positive modeled
ceiling **per run**, not a cap across all trials. The default matrix can authorize
16 times N. Read the [full context reservation and pricing assumptions](stage-5-runtime-hardening.md#usage-and-budget)
first. A live request needs at least 2,099,248 micro-USD headroom at the full
output cap. No live runs are included here. The live provider receives the same
public tasks and tools, **not** the scripted decisions, solution snippets or
hidden tests. There is no model effort setting for this adapter.

## What is held constant

The [fixtures](../../smat/evaluation/tasks.py) produce deterministic Git commits:
`parallel` has independent integer range and word-count functions;
`sequential` requires a balance transition and an undoable command ledger.
Each run starts at the same commit for its task, with the same goal, public
examples, model configuration (GPT-4.1 wire format, 32,768 prompt setting,
512 output cap), MCP schemas, two simultaneous permits, three cumulative slots,
120 s deadline, 64 attempts, 67,077,632 token ceiling and fixed cost ceiling
(default 1 micro-USD for the zero-rate script). All peers including independent
attempts share **one run budget**. The matrix runs serially in a fixed order.
Host load, startup latency, retries, scheduling and polling counts can vary.

| Variant | Start | Controller-enforced differences |
| --- | ---: | --- |
| `independent` | 2 | Private publication branches; no board, roster, DM, wake or recruitment access. |
| `fixed` | 2 | Shared branch and mutable board; no recruitment. A peer may finish early; no replacements. |
| `append` | 1 | Dynamic recruitment. No edits or deletions. Retired claims remain searchable until run stop. |
| `smat` | 1 | Dynamic recruitment, mutable board and automatic claim closure on retirement. |

The policy is durable, not just prompt text. The append-only retirement exception
is evaluation-specific. Ordinary runs do not advertise coding tools or change
retirement behavior. Initial size and access policy are experimental variables.
The [script](../../smat/evaluation/script.py) deliberately follows different paths
for these variables; its scores are positive controls, not independent samples
of model quality. For example, each independent script attempts the entire task.

## Publication and grading

Workers start with isolated clones of the fixture. For these two tasks the
workspace is a **single-file publication adapter**, not an arbitrary shell,
a shared mount, or a general Git server. `fetch()` reads the branch head and
`solution.py` (version zero is the fixture). `push(version, source)` submits
one complete replacement, at most 8,192 characters. Only the current version
can advance; refetch and integrate manually on `PUSH_CONFLICT`. The run lock,
receipt and immutable submission commit together. The author comes from the
lease. `check(version)` runs the public examples on that published snapshot.
There is no automatic merge. The authoritative version lives in MySQL, not the
worker's local file; recruits can fetch it and retirement does not erase it.

After cleanup the operator materializes each push as a Git commit on
`integration` or the independent member's branch; `main` stays at the starter.
The last published source (starter if no push) is graded once per branch.
The hidden inputs and expected outputs never enter the fixture, worker prompt or
board. Both checking and grading use disposable non-root, read-only, networkless
containers with no session volume, host mounts, Docker socket or API key.
The grader sends only source and inputs over stdin, limits time, processes,
output and memory, and compares JSON results on the host. Never execute an
untrusted submission on the host. Cases are functional checks, not proof of
algorithm choice, originality, or protection against benchmark gaming.

- `integrated_passes`: hidden cases passed by **one artifact**, not a union.
  For independent runs the first admitted attempt is selected before scoring.
  `independent_union_passes` separately counts unique passing case indices
  across attempts. Each artifact includes its branch, commit, push count,
  SHA-256 of source and zero-based passing case indices.
- `wall_ms`: creation to final cleanup, excluding fixture setup and hidden
  grading. `active_agent_ms`: sum of active lease intervals from readiness
  to wait, retirement or run fence, including idle time, excluding provisioning,
  suspension and cleanup. Concurrent intervals overlap. Crash detection time
  can overcount activity in fault tests; those tests are outside the matrix.
- `calls` and `budget` use gateway admissions, provider usage and modeled
  settled/reserved micro-USD. Uncertain reservations are not actual charges.
  Scripted calls cost zero and do not estimate live token usage.
- `claim_hits` counts explicit search hits, including repeated retrievals;
  `stale_claim_hits` counts those with an obsolete version, invisible note or
  terminal/leaving owner at search time. Neither measures private recall.
  `conflicts` counts rejected note/version, publication or request-key conflicts;
  `failed_transitions` counts rejected lifecycle calls and failed launches or
  checkpoints. Neither retries nor legitimate wake arbitration are failures.

## Opening demonstration and interruption

A claims the task, posts duplicate suggestions, recruits B, publishes the first
part and waits. B narrows A's claim, posts its own, recruits C once capacity is
available, publishes the second part and leaves a finding. After B retires,
C removes the duplicate, checks the integrated source, sends A a DM and wakes A.
A checks the current claim and finding and independently verifies the same
publication in its original private session. A and C retire.

```sh
SMAT_TEST_MYSQL=1 SMAT_TEST_COPILOT=1 python -m unittest discover -s tests -p test_evaluation.py -v
```

The integration test repeats this demo with a real supervisor SIGKILL immediately
after the first recruit commits, before the result returns. Copilot can buffer
the first journal write; the supervisor now requires a synced native user event
before forwarding the first recruitment on a lease. This is not an exactly-once
guarantee. In the scripted replay A continues without asking for a second B.
At C's wake the test advances the controller clock to the deadline of A's wait
and races the timer and peer transactions. Either cause is valid. It checks
identities, launch counts, one resume, no admitted inference while waiting, one
DM delivery, claim cleanup, both checks, hidden results and resource removal.

For manual cleanup after the matrix process dies, keep the printed run ID and
its trial repository. Follow [Stage 5 recovery](stage-5-runtime-hardening.md#interrupted-supervisor):

```sh
python -m smat stop RUN_ID
python -m smat recover RUN_ID --provider scripted-evaluation --repo /tmp/smat-demo/parallel-smat-1
```

Use the original provider for live runs. Recovery operates on a single run,
not the matrix or its Git/report export. Start a new matrix to repeat a trial.
