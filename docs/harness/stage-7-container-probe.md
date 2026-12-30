# Stage 7: single-container compatibility results

**Go for Stage 8 process supervision on trusted tasks. No-go for replacing the
isolated default or promising a hard model-call fence.** Two real Copilot CLIs
ran concurrently, stopped independently and restored their original sessions
in a replacement application container. A short delay in cancellation allowed
another inference request to reach the scripted provider.

[Run the probe](../../probes/harness/README.md) · [Stage 7 criteria](plan.md#stage-7--prove-the-single-container-deployment) · [Deployment design](README.md)

## What was tested

Linux ARM64, Docker Engine 29.9.2, cgroup v2, Debian 13, Python 3.12.16,
Node 24.19.0, Git 2.47.3, GitHub CLI 2.46.0, curl 8.14.1, jq 1.7 and GitHub
Copilot CLI 1.0.129. Local application image ID (not a registry manifest):
`sha256:ddb040bd4c7edafd0800156e6b5118c9a2111b828c7dd0ff48b432bd35348ae6`.
The runner resolves and prints the image ID once for both phases. The Python
base and CLI archive are pinned. OS packages and transitive dependencies may
change when rebuilding.

This image bundles the controller, supervisor and member tools. The test uses
[the original ACP probe](../../probes/copilot/probe.py), a small test driver,
the shared MCP server and SMAT argument schemas, the handoff renderer and Agensh
completion receipts. It does **not** run the isolated Docker supervisor inside
Docker, create a parallel scheduler, use MySQL or exercise transactional leases.
Those guarantees must be integrated in Stage 8. The production runtime is
unchanged.

## Offline matrix

One full start/remove/restore cycle on fresh Docker volumes and one on fresh
bind-mounted directories under `/smat-volume`. Each passed both reloads. No
host credentials or network access. `gpt-4.1` is a historical fixture label,
not a current Copilot model selection. See the [low-cost model choices](plan.md#provider-choice-applies-to-every-harness)
for future, separately authorized live checks.

| Check | Observed result |
| --- | --- |
| Boundary | UID:GID 10001:10001 owned and wrote both mounts. Read-only root, writable `/tmp` tmpfs, empty capability bounding set, no privilege escalation, 2 CPUs, 2 GiB RAM, 256 PIDs. No privileged mode, published ports, Docker socket, SSH agent or host home. |
| Provider | No Copilot route or credential overrides in the image. Only scripted child processes receive offline OpenAI-compatible loopback settings. The fixture checked the wire model, tool list and 512-token output setting. An unknown profile failed before launch. |
| Recruitment | One A process made an MCP `recruit` request. Only then did B start in its own Git worktree, with a different ACP session ID and its own MCP endpoint. Both ran in the original container, with a shared Copilot home. No Docker access was required. |
| Handoff and DM | B received the approved user text and visible ACP reply as quoted data. B's `send` became a user event for A alone. The sender retains its own outbound tool arguments. Neither private marker appeared in the other session's captured model requests. |
| Permissions | The wire tool list contained only `recruit`, `send`, `wait` and `members`. No shell or independent subagent tool was advertised. ACP requested approval for `members`; cancellation produced a failed tool update and no MCP execution. This is **not** a same-user sandbox. |
| Exit and wait | B suspended and its process group disappeared before A received the DM. A then suspended independently. The test verified actual completed wait results, stopped journals and no leftover child processes in either container. |
| Cold recovery | The replacement used `session/load`, never a fresh session. Both worktree branches and local files, task input, original private markers, wait results, incoming events and per-member completion receipts survived. The test checked replay and the next actual model inputs. It did not test abrupt power loss or restart during a mutation. |
| Negative checks | Unauthenticated `gh issue view` required login. Wrong or incomplete wait receipts, unexpected tools, private context leakage and inherited offline settings on the sign-in route were rejected in local tests. |

### Cancellation is not an inference fence

In each final run A cancelled immediately on the completed wait tool update
and the provider saw **0** further requests. B delayed cancellation by 100 ms
to simulate a busy dispatcher and **1** follow-up request arrived. The fixture
withheld the response and refused that request. Counts are observations, not
timing guarantees. A real provider could have accepted and charged it already.
The [isolated probe](../../probes/copilot/README.md) also saw a follow-up.

Visible ACP replies and tool receipts provide evidence without the gateway,
not a complete provider transcript, enforceable token totals or spend data.
Direct-mode usage remains unknown unless independently reported. Reject hard
inference budgets; retain isolated admission for workloads that require them.
Never infer that a wait succeeded from an ACP cancellation alone.

## Online checks, separate from inference

The access-only image used the same CLI versions and access script, with local
ID `sha256:4e5a6a338ba6f1858c07ac197b73544c76b2bf964f31182f63ffd5d10b120a28`.
The network-enabled container used the normal Docker bridge with no published
ports. Its dedicated home and work mounts reported mode 0700.

| Check | Result |
| --- | --- |
| Public web | Passed: fetched the [SMAT abstract](https://arxiv.org/abs/2612.34628v1) over HTTPS and checked its title. |
| Signed-out diagnostics | Neither CLI had access initially. No host login or token was imported. |
| Separate sign-ins and persistence | **Passed.** The operator completed separate Copilot and `gh` device logins. Copilot remote session listing (with an empty `GH_CONFIG_DIR`) and `gh auth status` both succeeded before and after removing the container and starting a new one with the same image and mounts. No re-login was needed. |
| Authorized issue read | Passed after replacement: `gh issue view` requested only the number of [microsoft/FreeHand#734](https://github.com/microsoft/FreeHand/issues/734). No publication or repository changes. |
| Subscription inference | **Not run.** Neither authentication nor a remote session listing proves subscription billing, model availability or concurrent signed-in ACP inference. |

The temporary container was stopped. The mounted home persists. No CLI output
containing account data or remote session details was included in this report.
This tests immediate replacement, not token lifetime, refresh, revocation,
account identity matching or unattended recovery after an extended outage.

There is no desktop keyring in the test image. Native file storage can leave
unencrypted credentials in the home. Only use it with explicit consent and
private storage. A failed check must not trigger an alternate account, provider
or silent login. Never mount this signed-in home into the scripted test or run
untrusted code alongside it. A same-user shell could read other members' files,
use the credentials or bypass tool restrictions.

## Practical constraints for Stage 8

- Copilot tried to launch `pipx` for an MCP `python -m` command on this build.
  `python -I /opt/smat/probes/harness/fixture.py` worked without downloading
  tools. Copilot also extracted a native addon into its home cache; a read-only
  home or a `noexec` cache prevented startup.
- Keep the member-bound transport independent of the model. The probe uses
  disposable loopback endpoints, not production authentication. Bind real
  channels to leases, revoke them before returning `wait`, and handle abrupt
  interruption and duplicate delivery before offering recovery.
- Preserve the distinction between **approved visible text** and private
  events. Never copy a CLI home or treat a model's own classification as
  approval. Worktree and session separation prevent accidental mixing only.
