# SMAT

SMAT is an experimental platform for building **Self-Managed Agent Teams**.

The project explores how teams of language-model agents can organize their own
work instead of relying on a single designer or orchestrator to fix roles,
team size, and information flow in advance.

## Inspiration

This repository takes inspiration from the arXiv paper
[**Self-Managing Agent Teams Achieve Collective Intelligence**](https://arxiv.org/abs/2612.34628v1),
by Xinglang Zhang, Hang Li, Donglin Bai, Yiqiu Guo, Xueting Han, and Jing Bai.

The paper proposes a team model in which every member has equal authority to:

- Recruit peers, wait, wake a waiting peer, or retire themselves.
- Adapt the team's size and structure as the work evolves.
- Post, search, edit, and delete shared context.
- Keep shared knowledge current as subtasks change or finish.

Its central idea is that collective intelligence emerges when organizing the
team becomes as collective as doing the work.

## Project Goals

This repository is a space to experiment with:

- Dynamic team membership and lifecycle management.
- Shared context that agents can publish and maintain.
- Equal organizational authority across team members.
- Coordination that adapts to tightly coupled, loosely coupled, and sequential
  work.
- Practical safeguards, observability, and resource limits for agent teams.

The platform is in an early experimental stage. Its architecture and APIs will
evolve as the project develops.

## Platform Plan

The [SMAT platform plan](docs/platform-plan.md) describes a new runtime for
GitHub Copilot CLI on a single Linux host, with dynamic member containers and
selective reuse of Agensh’s board and message delivery components. It covers
the eight agent operations, recovery rules, and prototype acceptance tests.

## Run a team

[Stage 1 setup and checks](docs/single-worker.md) cover MySQL migrations, the
local operator CLI, a fake runtime and a network-isolated Copilot CLI worker.
One member can post and search notes, stop and export a result. The default
scripted provider needs no credentials.

[Stage 2: equal peers](docs/equal-peers.md) adds dynamic recruitment, fresh or
copied handoffs, private messaging and delivery receipts. Run the three-peer
check using the fake runtime or three isolated Copilot CLI sessions.

[Stage 3: mutable board and retirement](docs/board-retirement.md) adds versioned
peer edits and deletes, self-retirement, automatic claim release and private
workspace archives. The offline demo runs two peers through retirement.

[Stage 4: suspend and resume](docs/suspend-resume.md) adds timed waits, peer
wakes, private session checkpoints and restart recovery at a wait boundary.
The offline demo restores a waiting peer in a replacement container and
checks delivery of its queued private message.

[Stage 5: runtime hardening](docs/runtime-hardening.md) adds operator pause and
resume, recovery after controller crashes, run-wide token and cost reservations,
urgent private notices and per-member operational views. Run
`python -m smat migrate` before using the new controls.

[Stage 6: evaluation](docs/evaluation.md) compares independent attempts, fixed
peers, dynamic peers with an append-only board and full SMAT on two small coding
tasks. `python -m smat.evaluation /tmp/smat-matrix` runs the offline matrix with
real Copilot CLI workers after migration. The [recorded results](docs/evaluation-results.md)
exercise coordination and artifact grading, not live model quality.

## Run the compatibility checks

From the repository root, with Python 3.12 and Node.js 24:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
node --test tests/*.test.mts
```

The [Copilot compatibility probe](probes/copilot/README.md) additionally needs
Docker. It runs the actual CLI against a scripted local provider, without user
credentials or paid inference.

```sh
python3 -m probes.copilot.build
python3 -m probes.copilot.probe
```

## Paper Resources

- [Abstract](https://arxiv.org/abs/2612.34628v1)
- [HTML version](https://arxiv.org/html/2612.34628v1)
- [PDF](https://arxiv.org/pdf/2612.34628v1)
- [TeX source](https://arxiv.org/src/2612.34628v1)

## Repository

This repository is maintained by `nelbertnoggins` as a personal experiment.
Issues and pull requests are disabled.
