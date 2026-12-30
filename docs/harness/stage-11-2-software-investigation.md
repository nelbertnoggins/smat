# Stage 11.2 — Autonomous software investigation, design and implementation handoff

**Proposed.** [Stage 11.1](live-trial-results.md) started with defined issues.
Can a team help decide **what to build and why**, then leave enough evidence
for a user to review the decision and a fresh team to implement it?

The reference problem is documentation across repositories. The result should
be useful to a small software organisation even if it rejects the design. We
are evaluating the handoff, not committing SMAT to a documentation product.

## User brief

> Our products span independently maintained repositories. Documentation goes
> stale, and readers have to know which repository to open. How can we keep
> knowledge close to its authoritative sources while offering a coherent place
> to find it? End users, operators, product owners, developers and AI agents
> need different answers. Some material must stay internal.
>
> Investigate the options and recommend what a small team should adopt, adapt
> or build. Show how it would work on the supplied examples. Give us a design
> we can review and a phased implementation plan another team could follow.
> Keep recurring authoring, review and administration work affordable.

Offer these starting points, **not requirements**:

- [Diátaxis](https://diataxis.fr/start-here/) distinguishes tutorials, how-to
  guides, reference and explanation by reader need, not by job title.
- [ASD-STE100](https://www.asd-ste100.org/) is a controlled language standard.
  Assess its applicability to software instructions. Trying selected writing
  principles is not evidence of formal compliance.
- [OpenWiki](https://docs.langchain.com/oss/openwiki/overview) targets durable
  agent context, with source-linked claims and cross-repository discovery.
  Distinguish documented features from capabilities actually tested here.

These address different questions. Allow alternatives, combinations or a
recommendation to keep existing tools. Do not require a portal, generated
wiki, particular file format, programming language or brainstorming method.

## Independent evaluation fixture

Reuse the private `smat-sandbox` repository as **storage**, not as a dependency
of the design. The following are proposed fixture names, not existing refs.

1. Leave Dockday on `main` and `baseline-v1` unchanged. Start an unrelated
   history on `fixtures/docs-ecosystem` and tag the reviewed input snapshot
   `docs-ecosystem-v1`. Record its full commit ID. Never move the tag or merge
   trial outputs into it.
2. Represent a customer portal, management API, background worker, infrastructure
   and product documentation as five directories. Give each an owner, version,
   representative source or configuration and existing guidance. Include a
   stale installation step, a renamed setting, a conflicting policy, an older
   supported release and a synthetic internal-only marker. No real secrets.
3. Keep the answer key, source/version map, held-out questions and independent
   checks on `operator` or outside the repository. Freeze them before starting.
   Do not mount that checkout, its history or this scoring guide for peers.
4. Use a clean export of the pinned tree for analysis. For implementation,
   import a standalone local Git checkout at the pinned revision, with the
   approved handoff files committed in a local-only child revision. Record both
   IDs and verify that only intended files are visible. Do not use a GitHub
   issue URL to select this fixture: the [issue importer](../../smat/github.py)
   uses the default branch. Keep the source mount read-only.

One repository makes this repeatable. Directory snapshots simulate ownership
and version skew; they **do not** test live multi-repository permissions,
independent CI pipelines, real access controls or cross-repository publication.
No new GitHub repositories, published solutions or production services needed.

## Five experiments

Run each once. These boundaries separate evidence for the evaluator; they do
not assign roles, team size beyond the single starter, or internal steps.
Use one investigation task **A**, an independent review task **B**, and a new
implementation task **C**. All runs start new sessions. A continuation can see
current shared notes and artifacts, so it is **not** a blind handoff.

| Experiment | Inputs and requested result | Independent assessment |
| --- | --- | --- |
| 1. Investigate (start A) | Brief, fixture and reference links. Return an evidence-backed comparison, assumptions, unknowns and a recommendation. | Check primary sources and competing ideas. Would different costs, versioning or audience needs change the decision? Separate measured results, vendor claims and estimates. |
| 2. Design (continue A) | Develop the recommendation into a blueprint, representative examples and a pilot plan. | Trace a fact from its owner to each reader. Check discovery, update and review paths, restricted content, failure modes, migration effort, milestones, dependencies and testable acceptance criteria. |
| 3. Challenge (start B) | Only the brief, clean fixture and exported investigation/design package. Request an independent review with concrete counterexamples and a standalone findings note (up to 5,000 characters). | Check findings against the hidden evidence. Note missed contradictions and false positives. A reviewer agreeing with the authors is not itself validation. |
| 4. Revise (continue A) | Supply B's findings note and the changed policy below. Return revised artifacts, decisions on findings and one bounded pilot proposal. | Diff versions. Check that rejected findings have reasons, stale claims were corrected and the plan, examples and tests agree with the new policy. |
| 5. Implement (start C) | After user acceptance, give a fresh team the fixture, approved package and pilot objective only. Request one working slice and local verification evidence. | Re-run checks on the exact delivered revision. Identify decisions C had to reinvent, questions it could not answer and any intervention needed. Do not count implementation success alone as proof of a good design. |

For B and C start **new tasks**, not `continue` or recovery. Transfer only the
selected files, with a manifest of versions and hashes. No board, private
messages, prior sessions, hidden tests or verbal walkthrough. For A's revision,
include B's findings note verbatim as quoted evidence in the continuation goal
(8,192 characters total). Keep A's original mount identity and contents stable
across runs. Record manual transfers. Missing deliverables or user approval
block dependent experiments; do not silently fill gaps for the team.

### Change introduced only in experiment 4

> To reduce storage costs, reports exported at or after 00:00 UTC on 1 April
> 2027 expire after seven days instead of thirty. Existing reports keep their
> original expiry dates. Revise the design, examples and plan accordingly.

Check examples immediately before, at and after the cutover.
Keep the following questions out of the brief. Start at the proposed reader
entry point, not an operator-supplied deep link. Record the path, answer,
supporting source and version, contradictions and whether help was needed.

| Reader | Acceptance question |
| --- | --- |
| End user | When do my old and new exports expire? |
| Operator | Which setting and checks govern cleanup in the deployed release? |
| Product owner | Who is affected, what remains unchanged and why? |
| Developer | Which component owns expiry, and which interfaces depend on it? |
| AI agent | Which source, tests and documents should change, and which version must retain the old guidance? |

Check that a public reader cannot find the internal marker in public pages,
search results or generated indexes. Count manually repeated edits to one fact,
not just pages generated. Distinguish human walkthroughs, fresh-agent evidence
and evaluator inspection. Mark untested audiences or controls **not observed**.

### Limit the implementation

The user reviews the revised package and accepts, rejects or defers **one**
small, locally testable slice. For example, a proposed cross-project index could
link a retention question to version-correct source pages without exposing
internal entries. A different design can propose an equivalent testable slice.
Freeze the selected behavior and independent checks before C starts. Do not
build the whole platform, deploy a site or install every candidate to compare it.

## Tooling and evidence

Use the [shared trial conditions](stage-11-3-general-purpose-tasks.md#trial-conditions)
with the workspace and transfer exceptions above. Allow public document lookup
in experiment 1 on synthetic, shareable inputs. Use only the supplied evidence
in experiments 2–5. Record which tools peers selected, obtained, built, reused
or lacked, along with manual setup and impact on quality. [Public lookup](stage-11-1-autonomous-workspaces.md#configure-a-task)
does not connect a command shell to package registries.

**Separate offline check, not a sixth model run:** in the same pinned runner,
check for Go and try building and running a supplied, dependency-free example
if available. Record the version, result and download policy. If Go cannot be
obtained, record **blocked: toolchain**, not a test failure. Do not rebuild the
image or require the design to use Go. This measures runner availability, not
autonomous language selection.

## Exit decision

Use the [common scoring rules](stage-11-3-general-purpose-tasks.md#scoring-and-exit-decision).
In `software-investigation-trial-results.md`, account for all five experiments,
the toolchain check and any skipped dependencies. Keep raw records private.
Report investigation quality, user acceptance, independent review, transfer
and verified implementation separately. A planned user decision is not coaching;
answering an omitted design question during implementation is assistance.

**Demonstrated** requires a defensible design, an independently reviewed and
user-accepted package, and a fresh team verifying a representative implementation
without private context or unplanned direction. If that does not happen, report
where the chain broke. Completing the evaluation does not certify the capability
or commit Stage 12 to building missing features.
