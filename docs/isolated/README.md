# Initial investigation and implementation: isolated teams

**Implemented, experimental.** This is the original single-host investigation
into whether Copilot CLI workers can form a self-managing team. It remains the
runnable implementation and a reference for testing the [proposed single-container
harness](../harness/README.md). It is not an installation guide for `/smat`.

## Run it

Start with [database setup and a single worker](stage-1-single-worker.md). Run commands
from the repository root. The fake runtime exercises the controller with MySQL
without Docker. Real Copilot workers require Docker and Node.js; their default
scripted replies exercise the protocol without a subscription or paid inference.
See [provider configuration](llm-providers.md) before choosing live OpenAI calls.

## Investigation and results

The [original platform plan](platform-plan.md) records the design targets. The
stage guides below describe what was built and how to check it; where a target
and a guide differ, the guide describes the implementation.

| Stage | Guide | What it establishes |
| --- | --- | --- |
| 0 | [Copilot compatibility probe](../../probes/copilot/README.md) | ACP cancellation, private reload and quoted handoffs; cancellation alone cannot fence model calls. |
| 1 | [Single worker](stage-1-single-worker.md) | MySQL migrations, controller leases, network-disabled worker and model gateway. |
| 2 | [Equal peers](stage-2-equal-peers.md) | Dynamic recruitment, fresh or copied context, private messages and delivery receipts. |
| 3 | [Board and retirement](stage-3-board-retirement.md) | Versioned edits and deletes, claim release, independent peers and workspace archives. |
| 4 | [Suspend and resume](stage-4-suspend-resume.md) | Timed waits, peer wakes, private checkpoints and wake scheduling. |
| 5 | [Runtime hardening](stage-5-runtime-hardening.md) | Recovery, operator controls, inference reservations and urgent messages. |
| 6 | [Evaluation](stage-6-evaluation.md) · [Recorded results](stage-6-evaluation-results.md) | Two coding fixtures across four team policies. Scripted answers test delivery, not relative model quality. |

The [Copilot SDK proposal](copilot-sdk-adapter-proposal.md) records an alternative
for subscription-backed runtimes. It was not implemented. The new plan investigates
CLI authentication inside the shared application container first.

## What stays useful

Keep the isolated path for controlled experiments, regression checks and tasks
requiring stronger containment. Its model gateway can reject an inference request
before forwarding it. That property does not automatically carry over to a local
CLI using the operator's subscription. Likewise, evaluation's single-file
publication is not a general Git or GitHub integration.
