# Agensh 1.6 findings for SMAT

[Proposed SMAT design](README.md) · [Implementation plan](plan.md)

The [1.6 announcement](https://github.com/microsoft/Agensh/blob/eab38a0f9204e42b824208620ec469575849af73/README.md)
and its implementation show a simpler way to run a team on a user's Linux host:

- **Invocation.** Agensh installs a [launcher skill](https://github.com/microsoft/Agensh/blob/eab38a0f9204e42b824208620ec469575849af73/agensh/skill/SKILL.md)
  in the user's Copilot, Claude Code or Codex skills directory. `/agensh` in
  Copilot or Claude Code, or `$agensh` in Codex, starts a team using that
  harness. Workers get the explicit task request, not the launcher's chat.
- **Authentication.** Its [Copilot adapter](https://github.com/microsoft/Agensh/blob/eab38a0f9204e42b824208620ec469575849af73/core/agent/copilot/config.py)
  launches the installed `copilot --acp` with the user's `COPILOT_HOME`, sign-in
  and model settings. The CLI already supports [GitHub authentication](https://github.com/github/copilot-cli#readme).
  A signed-in CLI using a Copilot model can use the user's entitlement without
  a second agent, SDK server or OpenAI API key. A configured custom provider
  is a different route; do not assume a successful launch proves subscription use.
- **Infrastructure.** The [skill deployment](https://github.com/microsoft/Agensh/blob/eab38a0f9204e42b824208620ec469575849af73/agensh/README.md#2-the-skill-on-your-system)
  runs native processes. It uses persistent Gitea repositories, per-run
  Mattermost with PostgreSQL, and a task-scoped SQLite board. A continued task
  keeps its repository and board, not the old chat. Benchmarks can still run
  in containers. Native execution and evaluation are independent choices.
- **Membership.** Agensh is not strictly fixed-size. The launcher sets an initial
  count (default four), operators can add or remove workers, and retirement can
  trigger replacement. SMAT instead gives **every peer** direct recruitment
  with a mandatory handoff, fresh or copied context, self-wait, explicit peer
  wake and self-retirement. A recruit can outlive its recruiter. A limit is a
  ceiling, not a target team size.
- **Shared context.** The [1.6 board](https://github.com/microsoft/Agensh/blob/eab38a0f9204e42b824208620ec469575849af73/core/board-service/README.md)
  supports edits, deletion, revision history, stale-edit rejection, current
  revisions in search, retiring claims and notifying affected readers. Live
  claims have author restrictions; past claims can still be found by search.
  SMAT already has a [versioned board](../isolated/stage-3-board-retirement.md).
  Investigate targeted change notices and task continuation, not a wholesale
  replacement or a silent change to SMAT's edit and claim rules.

Agensh [documents its unattended host permissions](https://github.com/microsoft/Agensh/blob/eab38a0f9204e42b824208620ec469575849af73/agensh/README.md#28-what-a-team-can-do-on-your-system).
SMAT proposes running the CLI processes inside one application container, not
on the host by default. Sign in inside that container and persist its own home;
do not mount the operator's personal home. This narrows host access without
isolating peers from each other.

Adopt the launcher idea, not the entire stack. SMAT already has durable
membership, a board and direct messaging. Git and GitHub can provide repository
collaboration without requiring local Gitea, Mattermost or an additional database
for chat. The [existing Agensh adaptations](../../third_party/agensh/README.md)
remain distinct from these 1.6 findings.
