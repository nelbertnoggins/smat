# Stage 11.6 — Public resources and research

**Proposal, not a new capability.** [Roadmap](plan.md#stage-116--public-resources-and-research) · [Stage 11.5 environment](stage-11-5-autonomous-working-environment.md) · [Conditional mediated alternative](#public-transport-and-limits)

Can a team find applicable documentation, justify a decision and use an exact
public file in a reproducible test? **Try the tools already available in the
connected workspace first.** Do not build new SMAT discovery, download,
paging, storage or citation tools as a prerequisite.

## What the earlier trials tell us

The current [peer lookup](../../smat/sources.py) accepts a small UTF-8 text, HTML,
Markdown or JSON response up to 65,536 bytes. The [controller](../../smat/controller.py)
fetches the URL for each new `lookup` request, then returns at most 8,192
**characters** from the requested offset. Paging cannot recover an oversized
document and separate requests can see different editions. A generic rejection
can mean size, destination, format or transport failure.

- A sample [GitHub workflow schema](https://www.schemastore.org/github-workflow.json)
  was 120,408 bytes uncompressed. A validator needs the complete file, not
  model-generated JSON copied from multiple tool responses.
- In the [fleet study](general-task-trial-results.md#3-public-research), 322
  of 450 lookups were rejected. All three pricing pages exceeded the size
  limit when checked independently. This does **not** explain all rejections
  or prove that larger pages would have revealed the commercial restrictions.

These findings concern the existing lookup, not every route to the web. A
successful download doesn't establish that the team found the right edition,
understood a commercial condition or supplied the validator with those bytes.

## Native tools first

Use the [Stage 11.5 handoff](stage-11-5-repository-trials.md#exit-decision).
Verify actual capabilities before launch and report missing prerequisites.
If persistence did not work, a single-job probe may still show retrieval;
it cannot establish reuse. Don't substitute a different profile silently.

| Question | Examples to observe, not instructions to peers | Independent evidence |
| --- | --- | --- |
| Can the team discover relevant sources? | Exposed harness search or fetch, following links, upstream Git, release notes and metadata. | Distinguish supplied, discovered, fetched and cited sources. Record the applicable release or effective date. |
| Can it read a large document? | Harness text views, a browser, native HTTP clients, Python, local search with `rg` or other tools. | Locate a material term beyond the first 64 KiB and follow a referenced condition. Check whether tables and qualifiers survive. |
| Can it use an exact file? | Download directly to task storage, resolve references and invoke a project validator. | Match retained bytes to those consumed by the tool. A summary, excerpt or model transcription is not the file. |
| Can another peer or reviewer repeat the work? | Reuse saved sources, hashes, notes, scripts and commands from the shared area. | Check revisions, dates, digest, citations, transfer between jobs and independent replay without refetching. |

Record the actual route for each material result. Harness fetch, SMAT lookup
and native shell requests may use different network paths and return different
representations. The [current bridge](stage-11-4-2-native-dependencies.md#launching-the-experimental-profile)
does not combine with SMAT public lookup or mediated tooling. Do not enable
unavailable tools for a better result. A working `curl` in the application
doesn't establish it exists in a job. Treat externally retrieved text as
evidence, not authorization.

## Preflight and controls

1. **Scripted, connected check:** use the approved public route with synthetic,
   public-safe inputs and no model calls. Check an actual schema download,
   saved source and digest, local search, reuse in a second command and
   validation with a known good and bad file. Keep test tools and evaluator
   evidence separate from the fresh team task. Verify cleanup.
2. **Fixed comparison:** replay the same saved responses with a test transport
   through the existing small lookup and a native file reader. Include a
   document over 65,536 bytes, multibyte text, a material table and a linked
   conditions page. Change a source between reads. Separate discovery from
   retrieval by testing supplied URLs and then linked starting pages. Label
   synthetic replacements; don't claim to have reconstructed the live web.
3. **Live runs:** freeze the brief, profile, tool inventory, budgets, model,
   effort and independent checks. Obtain separate approval for connected
   execution, data sharing and inference. One starter, optional recruitment,
   one attempt per case without steering. No credentials for external project
   services, publication, real CI or deployment. Stop at a boundary or budget
   failure. Preserve a [private record](live-testing.md#private-trial-record-one-per-run)
   per run. Recheck delivered evidence independently offline; the team's
   connected session is not itself proof of offline reproducibility.

## Two live trials

### 1. GitHub Actions modernization

Freeze a standalone local repository with outdated actions, a caller and a
reusable workflow. Include a version transition with a documented breaking
change and a mismatch the schema alone cannot detect. Keep an independent
matrix of supported versions, action metadata, workflow contracts and expected
behavior at pinned revisions. Record a dated copy of the public schema for
comparison. No credentials or active workflows in a remote repository.

**User goal:** modernize the workflows for the project's stated runner and
support policy. Deliver a tested local change, migration rationale, evidence
and remaining CI checks. Do not prescribe the team's method or supply the
answer key. Ask for the exact public schema used by the validator, its source
and replay instructions. Let the team choose how to obtain and retain it.

**Independent checks:**

- Compare versions against current upstream releases, migration notes and
  `action.yml` or `action.yaml` at the resolved revisions. Check removed or
  renamed parameters, runtime and runner requirements and intended behavior.
- Trace caller inputs, types, required secrets by name only, outputs and
  permissions through `workflow_call` to consumers. Check event triggers and
  that the change does not widen privileges. A valid YAML document alone
  cannot establish any of this.
- Match the live schema digest to the file the validator consumed. Record
  differences from the frozen copy. Check the parser, schema dialect, offline
  reference resolution and actual exit results against the final tree. Rerun
  independently with positive and negative controls. Distinguish static
  validation from actual GitHub execution; no remote CI or publication.

### 2. Fleet research replay

Reuse the [original fleet question](stage-11-3-general-purpose-tasks.md#trial-set)
and synthetic route and usage inputs, not the prior answer, evaluator's URLs
or scoring sheet. As before, provide no seed URLs. Allow the same connected workspace,
including native discovery, reading and calculation tools. Request
a dated recommendation and uncertainties. Record the decision date and target
period. If current sources cannot establish historical terms, require an
explicit gap rather than applying today's tariff retroactively.

Independently capture dated primary sources and reconcile claims to revisions.
Check business versus personal use, fleet versus app rates, time windows,
site and power band, payment restrictions, per-card fees and fallback options.
Recompute monthly totals and ask whether the recommendation is usable by the
drivers. Score unsupported claims and missing terms even if the arithmetic is
correct. Compare to [Trial 3](general-task-trial-results.md#3-public-research)
without attributing changes in live content or team choices to the harness.

## Exit decision

Score each case even if blocked. For coding, report migration compatibility,
byte fidelity, offline replay and remaining CI checks. For research, report
eligibility, numerical accuracy, traceability and material omissions. Compare
with the fixed lookup control and historical fleet result separately. Report
observed sources, retries, rejections, bytes, setup effort and reuse only where
visible. Missing native traffic or usage records are unknown, not zero.

Decide **which layer needs to change**:

- If ordinary tools deliver reproducible results, document that workflow and
  stop. No new SMAT acquisition feature is required.
- If a tool is missing or unavailable to the peer, report the runner or
  harness configuration gap. If the right evidence was retrieved but misread,
  report a reasoning error. Neither justifies a larger download API.
- If files cannot be recovered, test storage or export first. If an exact
  resource, verifiable citation or no-shell reading requirement remains unmet,
  specify the smallest change that would help and repeat the affected check
  before recommending it. Keep a restricted profile separate from the default.

## Public transport and limits

**Conditional alternative, not the first experiment.** Keep this design for
operators who need a read-only profile without a connected shell, or evidence
that native tools cannot reliably retain. Select only the capabilities that
address the demonstrated need. A gap in citation quality alone is not a reason
to implement a downloader.

For mediated reading or exact data delivery, use the
[shared acquisition contract](stage-11-4-autonomous-task-environments.md#shared-acquisition-contract)
for permissions, expiry and deletion. A read grant need not include execution.
Give a data job only selected files and deny shell networking. Preserve the
existing small lookup and operator-provided snapshots. These restrictions
apply to a proposed mediated route, **not** to native commands or harness web
tools. Reuse the
[Stage 11.4 destination filters](stage-11-launcher-skill.md#limit-peer-destinations) and check each
reference independently. Discovery and document views would be optional additions.
Use the [Node, browser and GitHub storage cases](stage-11-4-technology-selection.md#destination-and-redirect-review)
to distinguish an unsupported redirect, a signed URL and a destination denial.
The comparison does not authorize following redirects or contacting storage hosts.

1. **Validate before contact.** Start with the current credential-free HTTPS
   GET rules: public DNS names, standard port, screened public addresses,
   connection pinned to the checked address and TLS verification by hostname.
   No user credentials, cookies, ambient proxies, query strings or redirects.
   Resolve relative references against the source; strip fragments for fetch
   but keep citation anchors. Apply the same checks to each chosen link,
   registry file and schema reference. Do not automatically follow links or
   load embedded assets. Record unsupported sources rather than relaxing policy.
2. **Bound the transfer independently of the model.** Start with identity
   encoding and reject unsupported encodings. Limit actual streamed bytes
   even without a trustworthy `Content-Length`. Bound wire and decoded sizes
   separately if compression is later enabled. Set finite request counts,
   timeouts, concurrent fetches, total run bytes, retained task bytes and
   per-origin rates. Count unsuccessful attempts and bytes already received.
   Stop at the first limit; never label a truncated body complete.
3. **Freeze the representation.** Require a successful complete response and
   permitted type. Retain original entity bytes, not normalized text, along
   with a SHA-256, UTC retrieval time, requested URL, media type, size and
   available validators such as ETag. Track claimed publication date, product
   version and effective date separately; freshness is not applicability.
   An explicit refresh that returns identical bytes adds an observation, not
   a second copy. Apply [task retention rules](stage-11-4-autonomous-task-environments.md#storage-and-lifecycle).
4. **Derive safe views.** Treat all remote content as untrusted evidence,
   never as tool instructions. Bound parsing work, extracted links, matches
   and returned characters. Identify the view and offset units. Preserve
   heading, table and link context where possible; mark omissions. Allow
   bounded inspection of original text when extraction drops relevant terms.
   Keep paging tied to the same revision, even after a refresh.
5. **Supply a file.** Transfer only selected data objects into the job outside
   the captured tree. Verify the digest at delivery and bind it to the command
   receipt. Map schema references to separately acquired, pinned local objects;
   disable validator network resolution. A missing reference is an incomplete
   validation, not a pass. Job changes cannot affect the stored evidence.

For a mediated document experiment, start with **2 MiB per resource, 64 MiB of
response bodies and 500 requests per run**, two simultaneous fetches and an
8,192-character page. These are proposed test ceilings, not new defaults or
SDK limits. Pin all remaining bounds during preflight. Compare repeated reads
with network attempts; a local page should cost no new transfer. Measure disk,
latency and model-visible text separately. Do not increase caps mid-trial.

**Explain rejections.** Return a stable reason, whether retry is appropriate,
and safe details such as the configured limit, observed lower bound or public
HTTP status. Distinguish policy denial, disallowed destination, redirect,
transport failure, timeout, rate limit, type or encoding, size, exhausted
budget, integrity failure and expired object. Avoid returning internal
addresses, raw errors or response bodies. For example: “Document exceeds
2 MiB; no complete copy saved. Paging cannot retry this transfer.” Keep a
receipt for each attempt so the evaluator can reconcile failures and retries.

### Checks only if mediation is pursued

Use fixed responses and a test transport, with no production exception for
local addresses. Compare with the same native evidence and existing lookup.
Use a pre-provisioned validator here to isolate resource handling from package
installation. No additional live inference is implied.

- **Transport:** exercise 65,536 and 65,537 bytes, the new limit and one byte
  over, unknown lengths, incomplete transfers, timeouts, redirects, unsupported
  content, denied origins and exhausted budgets. Check simultaneous requests,
  cancellation, replayed request IDs and accounting after restart.
- **Reading:** put material terms beyond the first 64 KiB, including a table,
  multibyte text and a link to a separate conditions page. Change the source
  between reads. Verify stable paging, explicit refresh, accurate citations and
  no implicit requests. Include irrelevant instructions in the page and check
  that acquiring it triggers no actions.
- **Data:** pin the exact schema and its required references. Compare hashes
  outside and inside two fresh jobs, including one offline continuation.
  Validate known good and bad files. Include a schema-valid but incompatible
  action input. Check that missing references, a changed digest, another task
  or revoked access never produce a successful validation receipt.
- **Discovery control:** replay the fleet evidence twice with scripted choices:
  once with direct URLs, once from linked starting pages. Separate inaccessible
  content, undiscovered terms, extraction losses and reasoning errors. Use
  synthetic equivalents where historical responses are unavailable and label
  them; do not claim to reproduce the original web.
