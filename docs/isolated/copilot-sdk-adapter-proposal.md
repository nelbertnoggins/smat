# Proposal: a Copilot SDK runtime adapter for SMAT

**Status: deferred, not implemented.** For the general-purpose harness, try
[Copilot CLI over ACP inside the shared container](../harness/README.md) first. Revisit this SDK
alternative for managed deployments or per-request inference controls.

The current [Copilot CLI worker and model gateway](llm-providers.md) do not
use a GitHub Copilot subscription. This proposal adds no provider or command-line flags.

**If pursuing the SDK:** investigate one SDK-managed Copilot runtime child process
per active member. Authenticate with the operator's authorized GitHub Copilot
identity. Keep repository execution inside each member's isolated container.
This design needs neither a persistent runtime server nor a second agent loop.

## Why a runtime adapter rather than a provider adapter?

The existing worker runs the agent loop in Copilot CLI. Its gateway expects a
single Chat Completions request and returns a model response, which can include
tool calls. The [Copilot SDK](https://github.com/microsoft/copilot-sdk#architecture)
instead drives an **agent session**: one prompt can trigger multiple model calls,
tools and retries. A session's final answer is not the next model response the
CLI expects.

The SDK supports an in-process runtime, an SDK-managed child process over stdio
or TCP, and a standalone `copilot-runtime --server` process. The last option is
separate from the Copilot CLI and speaks JSON-RPC, not Chat Completions. The
[backend services guide](https://github.com/microsoft/copilot-sdk/blob/main/docs/setup/backend-services.md)
describes that deployment, not a subscription requirement.

## Options

### 1. Put an SDK client in the current inference gateway

```text
Copilot CLI worker → SMAT gateway → SDK client → runtime server → GitHub Copilot
```

This keeps the worker containers unchanged and the GitHub credentials on the
host. But forwarding each model request as a session prompt would put an agent
inside another agent. Both runtimes could manage context, interpret instructions
and decide when to call tools. The gateway would have to reconstruct the outer
CLI's tool calls and streaming responses from the inner session. **Do not pursue
this design** unless a supported single-inference interface becomes available.

### 2. Connect SDK workers to a shared runtime server

```text
SDK client A ─┐                            ┌─ Session A
              ├─ copilot-runtime --server ─┤             → GitHub Copilot
SDK client B ─┘                            └─ Session B
```

A shared server supports concurrent sessions without nested agent loops. It
also moves agent execution out of the worker containers. The service must route
workspace tools back to the correct container, isolate session storage and
permissions, and protect access to the runtime's control interface. A server
failure can interrupt every member. The existing gateway no longer sees model
requests automatically. **Keep this as an alternative** if process overhead
becomes a measured problem and shared-runtime isolation can be demonstrated.

### 3. Give each active member a dedicated SDK-managed runtime

```text
Trusted host, repeated per active member
  SMAT supervisor → TypeScript SDK dispatcher ⇄ Copilot runtime child (stdio)
                          │
                          ├─ Model requests → SMAT admission and accounting → GitHub Copilot
                          ├─ Team tools     → SMAT controller → MySQL
                          └─ Workspace tools → isolated member container → private Git checkout
```

**Investigate this first.** Use `RuntimeConnection.forSpawnedStdio()` rather
than loading the runtime into the supervisor or exposing a TCP service. Each
member gets a separate process, private runtime home and persistent session ID.
An individual runtime can stop for a wait or crash without taking down its peers.
The cost is an extra process per active member and a new tool-routing boundary.

A child process is **not a sandbox**. Start with `mode: "empty"` and explicitly
register only SMAT tools and approved workspace operations. Disable native
subagents and unrestricted host shell and file tools. Run repository code only
in the network-isolated workspace container. Keep GitHub credentials out of
workspaces, tool results, logs and exports. The supervisor alone manages Docker.

## What changes in SMAT?

| Concern | Existing CLI adapter | Proposed SDK adapter |
| --- | --- | --- |
| Session control | Host ACP dispatcher drives containerized CLI | Host SDK dispatcher drives a dedicated runtime child |
| Inference | Scripted replies or OpenAI via the HTTP gateway | GitHub Copilot subscription via SDK authentication |
| Admission | Gateway checks each completion request | SDK request handler calls the same controller policy before forwarding |
| Workspace | Private checkout in worker container | Private checkout in a tool-runner container |
| Resume | Reload the member's CLI session | Resume the member's SDK session with its original state and tool policy |

Keep the current adapter and its offline tests. Reuse the controller, leases,
team lifecycle, board, inbox, receipts and quota transactions. Record the adapter
and pinned runtime version with the run. Never switch adapters or silently start
a fresh conversation during recovery.

## Can SMAT still stop and meter inference?

The TypeScript SDK exposes an experimental [`models.requestHandler`](https://github.com/microsoft/copilot-sdk/blob/97b469c975836d0ee510b1f40a41ae3f4c5c303c/nodejs/src/types.ts#L4155-L4187).
Its [`CopilotRequestHandler`](https://github.com/microsoft/copilot-sdk/blob/97b469c975836d0ee510b1f40a41ae3f4c5c303c/nodejs/src/copilotRequestHandler.ts#L257-L275)
can intercept Copilot and BYOK model traffic over HTTP, streaming SSE and
WebSockets. Registration is runtime-wide, another reason to prefer one runtime
per member. This is a candidate enforcement point, not a verified guarantee.

Bind each handler to a host-issued member lease. Before forwarding an inference
attempt, check the lease, lifecycle state and run-wide limits. A WebSocket
connection can outlive a lease: checking only when it opens is insufficient.
Verify enforcement for each inference on a reused connection or disable that
transport and verify the HTTP path. If authorization fails, do not forward.

[Usage events and metrics](https://github.com/microsoft/copilot-sdk/blob/main/docs/features/usage-and-billing.md)
can report tokens, AI credits and quota. Do not treat credits as OpenAI dollar
costs. The SDK's [session credit limit](https://github.com/microsoft/copilot-sdk/blob/main/docs/features/session-limits.md)
is a **soft cap** checked after a response. Turn limits exclude retries and
auxiliary calls. Neither provides a hard, shared team budget.

## Compatibility probe and decision criteria

Pin a compatible SDK and runtime pair. Start with scripted transport and two
members. Use an [authorized GitHub identity](https://github.com/microsoft/copilot-sdk/blob/main/docs/auth/authenticate.md)
for a separate, explicitly approved live check that may consume subscription
allowance. Record versions, model, enabled transports and redacted results.

| Probe | Required evidence |
| --- | --- |
| Authentication and isolation | The intended Copilot account serves the live request. Neither workspace can access credentials, host tools or the other member's files and session. |
| Request coverage | Match outbound attempts to admissions, including retries, compaction, background calls and reused connections. Reject stale leases and fail closed if the handler or controller disconnects. |
| Wait, pause and retirement | Block new inference before returning the wait tool result. Force a follow-up call during cancellation. Observe no new admissions after the block and none while waiting. Repeat for pause, retire and stop. |
| Recovery and handoff | Replace one runtime and restore its private marker and prior tool results without duplicate delivery. Verify its peer continues, and fresh and copied recruits receive only permitted context. |
| Accounting | Compare observed calls with usage events and recovered totals. Race two members for the last allowance and verify uncertain charges remain reserved after interruption. |

Apply the [platform compatibility gate](platform-plan.md#copilot-compatibility-gate).
If isolation, lifecycle enforcement or faithful resume fails, keep the adapter
experimental and out of normal runs. If usage cannot be bounded before dispatch,
do not offer hard-budget runs for this adapter. Document any unsupported limits
rather than silently weakening them.
