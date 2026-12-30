# Stage 0: Copilot compatibility probe

This is a repeatable experiment for the [platform plan](../../docs/isolated/platform-plan.md), not a production worker. Run from the repository root with Python 3.12 and a Linux Docker engine. The CLI package is selected for the daemon's `arm64` or `amd64` architecture. Tested on Linux ARM64.

```sh
python3 -m probes.copilot.build
python3 -m probes.copilot.probe
```

The build downloads the native `@github/copilot-linux-*` 1.0.129 archive and verifies its pinned SHA-512 before building on a digest-pinned Python image. Alternatively supply `--archive /path/to/package.tgz` to the build command. Only the Dockerfile, verified archive (including the CLI license) and fixture enter the build context. The probe resolves the local image tag to an immutable image ID for all launches and prints it. Rebuild after changing the fixture. The image is for local testing; do not publish it as a standalone CLI distribution.

No host credentials, source tree or Docker socket are mounted. The workers run as a non-root user, with a read-only root filesystem, private writable volumes and `--network=none`. Docker build needs registry access unless the base and archive are already local. The probe removes its containers and volumes on normal completion and handled errors; it leaves the image for subsequent runs. After a hard interruption, inspect `docker ps -a --filter name=smat-probe-` and `docker volume ls --filter label=smat.probe=true` before removing abandoned resources.

## What passes

1. **A starts.** A minimal Python ACP client initializes Copilot, checks the CLI version and `loadSession` capability and opens a session. A loopback chat-completions fixture (`gpt-4.1` is a wire label, not a running model) accepts at most two requests per container, with at most 512 output tokens per request and a configured 32,768-token context. It scripts one assistant response and one call to `smat-marker`, the only exposed tool. The MCP process authenticates to the fixture using a per-launch token. The probe rejects token leakage in the captured model payload.
2. **A suspends.** The authenticated marker endpoint blocks further inference **before** returning its result. The host sends `session/cancel` on the ACP completion notification, checks the turn's cancellation and removes the container while preserving A's volume. A has no running process while B works.
3. **B starts independently.** A fresh session on a different volume receives an explicitly classified transcript through `smat.handoff.kickoff`. The test inspects the provider's actual input for the handoff and the approved user and assistant messages, and checks that A's private message and tool result are absent.
4. **A resumes.** A third container mounts A's original volume and uses `session/load` with A's original ID, never `session/new` as a fallback. The test requires the previous tool result in the ACP replay and the original private message and tool result in the next model request. It also checks that B's handoff did not enter A's history.

## Findings and limits

On the tested CLI build the tool result triggered a follow-up inference attempt before ACP cancellation took effect. The fixture refused it. The count may be zero on a different schedule. **Do not implement wait as ACP cancellation alone.** Revoke model admission before acknowledging the tool, then checkpoint and confirm the process has stopped before publishing `waiting`.

This tests the quoted-history fallback, not a native Copilot fork or automatic secret classification. Only a trusted adapter may mark a transcript entry shareable. Byte limits do not replace a model token budget. The fixture's token, request log and admission checks are inside the same disposable container; they are test instruments, not an isolation boundary. Stage 1 still needs the external supervisor, member-authenticated tool service, durable run ledger and gateway enforcing real provider limits. No paid model, cost accounting, crash consistency or production dispatcher is tested here.
