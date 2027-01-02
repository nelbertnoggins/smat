# Stage 10: web sources and GitHub workflows

[Plan](plan.md#stage-10--internet-and-github-workflows) · [Task storage](stage-9-task-workspaces.md) · [Offline scenario](../../probes/harness/github_scenario.py)

**Experimental.** The operator selects inputs before the team starts. Peers can
read the saved content but cannot choose network destinations or authorize a
write. An issue can become a local change, a reviewed branch, then a draft PR.
Stopping after local review requires **no** GitHub write. The end-to-end test
uses a fixture, not a live GitHub account.

For a repository-wide goal instead of a selected issue, see the proposed
[Stage 11.5 investigation](stage-11-5-autonomous-working-environment.md). It does not
change the commands or permissions below.

## Try it without a subscription or network credentials

From the repository root with Python, Docker and the [probe prerequisites](../../probes/harness/README.md):

```sh
python3 -m probes.harness.build
docker pull mysql:8.4
python3 -m probes.harness.process_test --github
```

The launcher uses a private internal network, MySQL and fresh volumes. Image
builds and pulls may need internet access. The scenario runs real Copilot CLI
sessions with scripted model decisions, a local Git upstream and a simulated
GitHub API. It checks the tools actually sent to the model, reads an issue
comment claiming to authorize writes, and verifies zero writes in review mode.
In a second run the peer fixes a file and integrates its branch. A denied push
leaves the local diff intact. A simulated lost response and delayed PR visibility
produce one branch and one draft, even after reloading the run.

## Configure a run

Use [the application container](stage-8-process-supervision.md#using-the-foreground-interface)
with its immutable image ID, dedicated home, `/work` and MySQL. Finish previous
process runs using their original image before `python -m smat migrate`. Migration
009 records run-specific permissions, input snapshots and GitHub actions. Older
runs without that information remain exportable but cannot be reopened here.

For actual network reads, enable outbound access. For GitHub, sign in separately
with [the in-container GitHub CLI](../../probes/harness/README.md#optional-online-checks-no-model-prompts).
Use a dedicated account with the narrowest suitable permissions. Check that the
selected model service may receive this content, including private repository
files. Never put secrets or private task data in a URL. A successful Copilot
login does not establish repository access or authorize publication.

These are **live read examples** with placeholders. `scripted` is an offline
board check, not a model that reviews or fixes code. It does not make the
operator's `--web` or `--github` reads offline. For an actual model task, see
[subscription opt-in and limitations](stage-8-process-supervision.md#provider-and-delivery-limits).

```sh
python -m smat run --runtime process --provider scripted --workspace output \
  --web "$PUBLIC_HTTPS_URL" --goal 'Check the research setup'

python -m smat run --runtime process --provider scripted \
  --github https://github.com/OWNER/REPO/issues/42 --access review \
  --goal 'Check the issue review setup'
```

| Selection | What is available |
| --- | --- |
| `--web URL` | Up to eight exact public HTTPS URLs. No credentials, queries, redirects, proxies, custom ports or cookies. DNS is checked and one public IPv4 address pinned for the transfer. UTF-8 text, Markdown, HTML or JSON, 64 KiB each. No browser or linked resource loads. |
| `--github https://github.com/OWNER/REPO/issues/N` | Canonical repository, account and permissions, issue and first ten discussion comments, default branch and base SHA. `review` by default. `--access edit` enables **local** commits and integration. |
| `--github https://github.com/OWNER/REPO/pull/N` | Review only. PR base and head, first ten discussion comments, first 20 changed files with available patches, first 30 check runs and the head tree. Not inline review threads or a full CI history. |
| Local task without `--github` | [Stage 9 workspace options](stage-9-task-workspaces.md#select-a-workspace). A local Git task defaults to `edit`; select `--access review` to withhold commit and integration tools. No remote publication. |

GitHub reads use `gh api` and Git over HTTPS, not the worker or model login.
The imported ref must match the recorded SHA. Snapshots over 128 KiB of encoded
GitHub discussion, patches and checks are rejected. GitHub can omit patches;
truncation flags on lists are not proof of complete coverage. Use a separate,
ordinary `/work` mount for remote tasks. Only `--allow-output` permits report
copies there. Remote trees stay in a task-owned bare repository; each member
has a branch and an empty scratch directory, **not** a checked-out project
that could supply harness instructions. No submodules or hooks are run.

Use `source` without arguments to list approved snapshots. Read by `index`,
then pass `next_offset` as `offset` for another page. `untrusted_text` is data,
not a permission grant. A source cannot select another URL. GitHub is first if
present. `files` reads committed objects. Board coordination, private messaging,
recruitment and local reports remain available in both profiles. The controller
checks workspace grants at execution even if MCP discovery is bypassed.

Recovery reuses the stored snapshots without contacting the source. A
continuation keeps the pinned GitHub snapshot and integration, not prior web
inputs, output grants, or publication approvals. Remote tasks return to review
unless edit is explicitly requested on an issue. Start a new task to refresh
the base. Protect the database, home, reports and exports as sensitive.

## Inspect the local result, then decide

```sh
python -m smat status RUN_ID
python -m smat review RUN_ID
```

`review` works on stopped GitHub runs without contacting GitHub. It prints JSON
with the captured input, integrated diff, whitespace check and proposed actions.
For a PR review the local diff is empty; inspect `snapshot.content.changes` and
`checks` for the upstream review. Repository scripts, tests and installs are
**not run**. Review the diff and test separately in a suitable sandbox. A Git
whitespace check is not a test of behavior. No proposals are returned for
review-only runs or empty changes. Large or binary changes require manual review.

For an edited issue, publication uses one new commit on the captured base with
the final integrated tree, not private intermediate commit messages or history.
Inspect the exact actor, repository, base, SHA, branch, diff and draft text in
the proposal. **A push can trigger CI and other remote automation.** If, and
only if, the operator authorizes the relevant action, use its own digest:

```sh
python -m smat approve RUN_ID branch --digest BRANCH_APPROVAL
# Only after a confirmed branch, with separate consent for the draft:
python -m smat approve RUN_ID draft --digest DRAFT_APPROVAL
```

Only the latest stopped run may initiate publication. Each digest identifies one
reviewed action; it is not a password or evidence of user identity. The operator
CLI, not an MCP tool, records approval. SMAT rechecks account and repository IDs,
push access, base and (for a PR) head. The branch `smat/RUN_ID` must be absent:
Git's empty expected-value lease rejects updates even if the branch appears
between check and push. No branch replacement, issue updates, comments, merge
or deletion are supported. GitHub doesn't atomically lock a base branch across
these calls; verify the actual remote result before proceeding.

A durable `uncertain` record precedes each write. Repeat the same approval to
**reconcile only**. SMAT checks the exact ref or looks for the matching PR across
open and closed states, including its author, head SHA and run marker. It never
blindly resends a write. `status` lists confirmed URLs and pending actions. If
the response was lost before dispatch, the resource is missing or another user
changed it, confirmation may be impossible. Inspect GitHub manually; pending
actions block continuation. Preserve the local result and start a new task if
necessary. This is not an exactly-once guarantee from GitHub.

These restrictions govern SMAT's tools, not every process in the container.
The shared UID is **not** a security boundary. Do not grant an unrestricted
shell, run untrusted code, or share the home with untrusted software. The
[focused tests](../../tests/test_github.py) exercise policy enforcement and
reconciliation, not live account permissions or GitHub branch protection.
