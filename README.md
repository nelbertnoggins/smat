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

## Try the harness

[Start with the Stage 11 CLI and `/smat` guide](docs/harness/stage-11-launcher-skill.md).
The offline walkthrough needs Docker but no model account. A task keeps running
when its launcher chat or terminal closes.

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

## Documentation and status

**Experimental: [General-purpose, self-managing harness](docs/harness/README.md).**
The [new plan](docs/harness/plan.md) puts the team in one application container
with persistent `/smat-home` and `/work` mounts. Give the team an objective,
from researching a question to resolving a GitHub issue, without prescribing
its size or roles.
The [Stage 7 container probe](docs/harness/stage-7-container-probe.md) demonstrates
concurrent Copilot sessions and cold recovery with scripted inference.
The [Stage 8 process supervisor](docs/harness/stage-8-process-supervision.md) now runs
real Copilot peers with durable leases inside that container.
[Stage 9 task workspaces](docs/harness/stage-9-task-workspaces.md) support cited reports,
local Git integration and fresh teams continuing an existing task.
[Stage 10 web and GitHub workflows](docs/harness/stage-10-github-workflows.md)
add operator-selected sources, review-only GitHub tasks and separately approved
branch and draft PR creation. The [Stage 11 launcher and skill](docs/harness/stage-11-launcher-skill.md#configure-launcher-defaults)
accept one task description and operator-configured defaults.
[Stage 11.1 autonomous workspaces](docs/harness/stage-11-1-autonomous-workspaces.md)
add shared drafts, opt-in disposable command containers and revision-linked
verification. In the [live issue-to-PR trial](docs/harness/stage-11-1-autonomous-workspaces.md#live-exit-trial),
one starting peer recruited a tester. Both verified the final revision and the
team prepared a local PR without operator intervention.

**Available today: [Isolated investigation and implementation](docs/isolated/README.md).**
Follow the [setup guide](docs/isolated/stage-1-single-worker.md) for the MySQL-backed
controller, fake runtime or network-isolated Copilot workers. The default
[scripted provider](docs/isolated/llm-providers.md) needs no credentials.
[Evaluation](docs/isolated/stage-6-evaluation.md) is an optional test of coordination
and artifact delivery, not the goal of the harness.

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

## Development

This project is being developed with assistance from [Freehand](https://github.com/microsoft/FreeHand)
using its [GitHub Copilot adapter](https://github.com/microsoft/FreeHand/blob/main/docs/copilot.md).
Freehand is a development tool, not a SMAT runtime dependency. Running Freehand
as a [SMAT worker](docs/harness/plan.md#freehand-investigation) is a separate proposal.

## Citations

### SMAT

The [SMAT paper](https://arxiv.org/abs/2612.34628v1) defines the self-managing
team model and the peer operations that guide this project.

```bibtex
@misc{zhang2026selfmanagingagentteamsachieve,
      title={Self-Managing Agent Teams Achieve Collective Intelligence},
      author={Xinglang Zhang and Hang Li and Donglin Bai and Yiqiu Guo and Xueting Han and Jing Bai},
      year={2026},
      eprint={2612.34628},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2612.34628},
}
```

### Agensh

This project adapts [board search and delivery receipts](third_party/agensh/README.md)
from [Microsoft Agensh](https://github.com/microsoft/Agensh#citation).

```bibtex
@article{zhan2026agensh,
  title   = {Agensh: Scaling Organizational Intelligence to 1,024 Agents},
  author  = {Zhan, Zhihao and Song, Ting and Dong, Li and Huang, Shaohan and Lian, Jianxun and Xia, Yan and Wei, Furu},
  journal = {arXiv preprint arXiv:2609.26781},
  year    = {2026},
  url     = {https://arxiv.org/abs/2609.26781}
}
```

### Freehand

[Freehand: The Bitter Lesson Comes to Agent Harnesses](https://arxiv.org/abs/2612.02442v2)
describes the agent harness used during development.

```bibtex
@article{zeng2026freehand,
  title  = {Freehand: The Bitter Lesson Comes to Agent Harnesses},
  author = {Zeng, Zezi and Zhao, Yuke and Tian, Muzhao and Yang, Yifan and Dai, Qi and Liu, Bei and Qiu, Kai
            and Luo, Zhaoxin and Li, Ji and Fu, Rao and Castro, Carlos and Fu, Shengyu and Zhuang, Bohan
            and Zhu, Jihua and Luo, Chong},
  journal = {arXiv preprint arXiv:2612.02442},
  year   = {2026}
}
```
