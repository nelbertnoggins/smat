# SMAT documentation

| If you want to… | Start here |
| --- | --- |
| Start a team and use `/smat` | [Stage 11 launcher and skill](harness/stage-11-launcher-skill.md) |
| Understand the single-container design | [General-purpose harness](harness/README.md) · [Agensh 1.6 findings](harness/agensh-1.6.md) |
| Inspect web sources, issues or pull requests and review publication | [Stage 10 GitHub workflows](harness/stage-10-github-workflows.md) |
| Assess autonomous teamwork or run a live issue trial | [Nine live trial results](harness/live-trial-results.md) · [Trial runbook](harness/live-testing.md) |
| Evaluate software research, design and implementation handoff | [Stage 11.2 trials](harness/stage-11-2-software-investigation.md) · [Results](harness/software-investigation-trial-results.md) |
| Evaluate non-software research, data and document tasks | [Stage 11.3 trials](harness/stage-11-3-general-purpose-tasks.md) · [Offline preflight](harness/stage-11-3-preflight.md) · [Results](harness/general-task-trial-results.md) |
| Evaluate tooling and native dependency management | [Stage 11.4 task environments](harness/stage-11-4-autonomous-task-environments.md) · [Stage 11.4.2 connected jobs](harness/stage-11-4-2-native-dependencies.md) |
| Investigate autonomous work and multi-issue Git workflows | [Stage 11.5 environment](harness/stage-11-5-autonomous-working-environment.md) · [Connected trial plan](harness/stage-11-5-repository-trials.md) |
| Evaluate public resources with native tools first | [Stage 11.6 research proposal](harness/stage-11-6-public-resources-and-research.md) |
| Test the disposable application container | [Stage 7 results and limits](harness/stage-7-container-probe.md) · [Run the probe](../probes/harness/README.md) |
| Review milestones, trade-offs and acceptance checks for the shared application container | [Harness plan](harness/plan.md) · [Coding priorities](harness/plan.md#priorities-after-stage-113) · [After Stage 13](harness/plan.md#after-stage-13) |
| Compare planned harness and model provider choices | [Provider profiles](harness/plan.md#provider-choice-applies-to-every-harness) · [OpenCode and other candidates](harness/plan.md#stage-13--opencode-first-then-other-harness-candidates) |
| Assess replacing MySQL | [PostgreSQL port and acceptance checks](harness/plan.md#postgresql-as-a-replacement-for-mysql) |
| Run the existing controller, Copilot workers or offline checks | [Isolated investigation and implementation, stages 0–6](isolated/README.md) |
| Check which providers actually work today | [Isolated runtime providers](isolated/llm-providers.md) |

Both tracks use the same idea: peers organize the work; the controller records
and enforces their decisions. The new plan changes how a member runs and what
it can access. It does not replace the working implementation or make the
proposed skill available today.
