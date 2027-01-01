# Stage 11.5 — Public resources and research

**Proposal, not available today.** [Roadmap](plan.md#stage-115--public-resources-and-research) · [Stage 11.4 task environments](stage-11-4-autonomous-task-environments.md)

Can a team find current documentation, cite the applicable version and **use
an exact public file in an offline test**? A developer needs more than excerpts
of a schema. A researcher needs more than a successful download of a price
list. Test retrieval, discovery and the resulting decision separately.

Mediated retrieval here is for specific files and reproducible citations.
The [experimental native package-manager route](stage-11-4-2-native-dependencies.md#exit-decision)
is independent. Neither capability grants the other or requires SMAT to
maintain a deployment-wide network policy.

## Why not just raise the limit?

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

Increasing the response limit alone adds context cost without preserving a
version. A browser or search service could expand discovery but adds another
external service, permission and reproducibility problem. First test bounded
HTTPS retrieval, link discovery and local search over saved documents. No
interactive browser, login, JavaScript, general crawler, authenticated API,
search subscription or networked command shell in this stage.

## Proposed operator choices

Apply the [shared acquisition contract](stage-11-4-autonomous-task-environments.md#shared-acquisition-contract),
including quotas, expiry and deletion. Keep `network=offline`, existing small
`lookup` and operator-selected `--web` behavior unchanged. The following are
opt-in capabilities, not launcher flags. Display which are available, allowed
origins, outstanding budget and retention before starting or continuing.

| User need | What a peer can do | Evidence to retain |
| --- | --- | --- |
| Discover | Start from a known or supplied public URL. Inspect a bounded list of resolved links and titles. Choose which to follow within policy. | Seed, referring document, link target and outcome. Distinguish supplied, guessed, discovered and actually fetched URLs. |
| Read | Fetch once and inspect bounded passages, headings or literal matches from that snapshot without another network request. | Immutable document ID, retrieval time, title, section or offset, applicable version and a short supporting excerpt. |
| Acquire data | Request the entire resource and select it by ID for an isolated job. No need to emit its contents to the model. | Source, MIME type, byte count and digest of the exact file supplied to the job. |
| Reuse | Reopen an authorized snapshot or supply it again offline. Request a refresh explicitly when network access is permitted. | Original revision, new revision if changed, timestamps and access decision. Never replace evidence under a citation. |

A read-only research profile needs neither an execution broker nor a package
registry. A coding profile can add data acquisition, reuse and isolated
execution with a preselected validator environment. Grant [tool acquisition](stage-11-4-autonomous-task-environments.md#design-decision-to-test)
separately if the team must obtain the validator. Downloading a file never
runs it or adds it to the repository. Do not grant public requests on private
inputs by default: even a URL path can disclose task information.

## Public transport and limits

Use one controlled fetch path, with distinct media and origin policies for
reading, data and package distributions. Reuse the [Stage 11.4 destination
filters](stage-11-launcher-skill.md#limit-peer-destinations) and check each
reference independently. Discovery and document views are Stage 11.5 additions.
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

For the document experiment, start with **2 MiB per resource, 64 MiB of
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

## Offline comparison before live work

Use the [shared evaluation protocol](stage-11-4-autonomous-task-environments.md#evaluation-protocol-for-both-stages).
Replay fixed responses through a test transport, not a production exception
for local addresses. Compare the current lookup and proposed profile on the
same bytes. Keep the independent originals and expected answers outside the
workspace. Use a pre-provisioned validator here to isolate resource handling
from installation failures.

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
answer key. Permit public reading, exact file acquisition and the Stage 11.4
tool profile. If an environment is supplied instead, record that explicitly.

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
or scoring sheet. As before, provide no seed URLs. Allow public discovery and
reading, plus offline calculations; no tool downloads are necessary. Request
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

Account for both trials, even if blocked. Stop after one attempt each under
the approved profile. Stop earlier on a boundary or budget failure. Report:

- requests, distinct sources, rejections by reason, bytes, cache reuse, useful
  evidence and material sources missed, compared with the fixed lookup control;
- exact file delivery, offline repeatability, compatibility findings and what
  still needs real CI, separate from any tool installation result;
- decision accuracy, traceable claims, unresolved eligibility and whether
  discovery, retrieval, interpretation or stale evidence limited the answer.

Require byte fidelity, bounded access, useful diagnostics and successful
independent offline replay before recommending a data profile. Require
improved decision evidence, not just more successful requests, to claim a
research improvement. Leave broader discovery services and operator interfaces
for separate decisions; do not expand this trial to obtain a pass.
