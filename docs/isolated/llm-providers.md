# How Copilot workers connect to an LLM

The [isolated runtime](README.md) uses **GitHub Copilot CLI as the agent runtime**, not as the inference
provider. Workers send model requests to a local relay. The host decides whether
those requests go to an offline script or to the OpenAI API. Neither mode uses
your GitHub Copilot subscription.

## Currently supported providers

| Provider | Status |
| --- | --- |
| Scripted offline provider | Implemented and tested |
| OpenAI API | Implemented, mock-tested |
| OpenAI-compatible provider | Not implemented |
| GitHub Copilot subscription | Not implemented |
| Anthropic | Not implemented |
| Azure OpenAI | Not implemented |
| OpenRouter | Not implemented |
| Local models (Ollama, vLLM) | Not implemented |

The worker relay uses the OpenAI Chat Completions format, but the host gateway
does not support a custom upstream URL for other OpenAI-compatible providers.

The [general-purpose harness plan](../harness/plan.md) proposes using the
signed-in Copilot CLI inside a shared container. The [SDK adapter proposal](copilot-sdk-adapter-proposal.md)
is a separate, deferred alternative.

## Choosing a provider

After [setting up the database and worker image](stage-1-single-worker.md), run the
real Copilot CLI with the default offline provider:

```sh
python -m smat run --runtime copilot --provider scripted --repo . \
  --goal 'Check the board'
```

This exercises the CLI and SMAT tools with predetermined replies. It needs no
API key and does not solve arbitrary tasks. The team demos and the default
[evaluation](stage-6-evaluation.md) also use scripted replies.

**Legacy paid path, not a current model recommendation.** The isolated adapter
hard-codes `gpt-4.1` and its historical pricing. Verify model availability and
pricing on the OpenAI API before relying on this path. The [preferred Copilot
models](../harness/plan.md#provider-choice-applies-to-every-harness) are for a
different route, not drop-in replacements for this API or its cost estimates.

The original invocation requires `OPENAI_API_KEY` in the host environment and
explicit selection of `openai`:

```sh
python -m smat run --runtime copilot --provider openai --repo . \
  --goal 'Suggest a team plan for reviewing a Python package' --max-calls 4
```

Live mode sends model inputs, including conversation history and tool results,
to OpenAI. Use only approved data. The OpenAI adapter has been tested with a
mock HTTP transport, not a paid API call. It currently targets `gpt-4.1` at
`https://api.openai.com/v1/chat/completions`.

## Request path

```text
Worker container (no external network)
  Copilot CLI
      │ POST http://127.0.0.1:8181/v1/chat/completions
      ▼
  Local HTTP relay
      │ Docker stdin/stdout
      ▼
Host
  SMAT supervisor  ── attaches the worker's run ID and lease
      │ in-process FastAPI request
      ▼
  Model gateway    ── checks permissions, request limits and team budget
      ├── Scripted provider (local, default)
      └── OpenAI API (HTTPS, host credentials, explicit opt-in)
```

The [worker relay](../../smat/worker/bridge.py) passes only the request path and
JSON body to the [supervisor](../../smat/supervisor.py). The supervisor accepts
only the chat completion route and permitted SMAT tool routes. It supplies the
run ID and lease itself; no host port is published. This channel is separate
from the ACP connection that controls the Copilot session.

The [FastAPI endpoint](../../smat/api.py) checks the worker's lease and reserves
usage before calling the [provider adapter](../../smat/gateway.py). Only the host
adds the upstream API key. The gateway buffers the bounded response, accounts
for usage and returns the reply through the same relay.

Centralizing these checks lets SMAT block new model calls when a member waits
or retires, or when an operator pauses or stops the run. It cannot undo requests
already admitted. See [usage and budget](stage-5-runtime-hardening.md#usage-and-budget)
for per-member accounting and run-wide call, token and modeled cost limits.

## Worker configuration

The [worker image](../../smat/worker/Dockerfile) inherits Copilot CLI's custom
provider settings from the [probe image](../../probes/copilot/Dockerfile). The
supervisor sets the model and token limits when creating each container. The
effective settings are the same for scripted and live runs:

```sh
COPILOT_PROVIDER_TYPE=openai
COPILOT_PROVIDER_WIRE_API=completions
COPILOT_PROVIDER_BASE_URL=http://127.0.0.1:8181/v1
COPILOT_MODEL=gpt-4.1
COPILOT_PROVIDER_MAX_PROMPT_TOKENS=32768
COPILOT_PROVIDER_MAX_OUTPUT_TOKENS=512
```

`COPILOT_PROVIDER_TYPE=openai` selects the **wire format**, not the upstream
service. The base URL always points to the relay inside the container. Use the
host's `--provider` option to choose whether inference leaves the host.
