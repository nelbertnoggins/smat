# Recorded Stage 6 runs

**Offline protocol check, not a model-quality comparison.** [Method and
reproduction](stage-6-evaluation.md). On 2026-12-28 one Linux arm64 host ran
`python -m smat.evaluation OUTPUT` with Copilot CLI 1.0.129, worker image
`sha256:2751e63d8e1b7201076c6b59f28954f758232c40aa7bec7ca5063d66034859e1`
and the `scripted-evaluation` provider. No paid inference. Other integration
checks ran on this host during the matrix; timing is descriptive only.

The two trials each used a new repository, run and team for every row. All
16 stopped with `turn_complete`; no failed transitions or conflicts. Cost and
reserved usage were zero throughout. All four policies published the same
prewritten answer per task. **The scores verify delivery of those answers,
not that SMAT improves code quality.** The scripted append-only runs retrieved
B's retired claim twice each (C and then A). With claim release enabled, the
same two searches omitted it. Fixed and independent scripts did not search.

| Task | Variant | Trial | Members | Calls | Wall ms | Active agent ms | One file /8 | Union /8 | Stale / claim hits |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| parallel | independent | 1 | 2 | 10 | 6605 | 1197 | 8 | 8 | 0/0 |
| parallel | fixed | 1 | 2 | 12 | 5188 | 1676 | 8 | — | 0/0 |
| parallel | append | 1 | 3 | 30 | 14032 | 3782 | 8 | — | 2/5 |
| parallel | smat | 1 | 3 | 30 | 13647 | 2769 | 8 | — | 0/3 |
| sequential | independent | 1 | 2 | 10 | 4710 | 1442 | 8 | 8 | 0/0 |
| sequential | fixed | 1 | 2 | 12 | 5192 | 1599 | 8 | — | 0/0 |
| sequential | append | 1 | 3 | 30 | 11151 | 3965 | 8 | — | 2/5 |
| sequential | smat | 1 | 3 | 32 | 11300 | 3788 | 8 | — | 0/3 |
| parallel | independent | 2 | 2 | 10 | 6134 | 1044 | 8 | 8 | 0/0 |
| parallel | fixed | 2 | 2 | 12 | 5045 | 1415 | 8 | — | 0/0 |
| parallel | append | 2 | 3 | 30 | 11322 | 4023 | 8 | — | 2/5 |
| parallel | smat | 2 | 3 | 32 | 11236 | 3960 | 8 | — | 0/3 |
| sequential | independent | 2 | 2 | 10 | 4738 | 1221 | 8 | 8 | 0/0 |
| sequential | fixed | 2 | 2 | 12 | 5189 | 1953 | 8 | — | 0/0 |
| sequential | append | 2 | 3 | 28 | 11913 | 2942 | 8 | — | 2/5 |
| sequential | smat | 2 | 3 | 32 | 10796 | 3869 | 8 | — | 0/3 |

Every cooperative branch contains two publications; each private attempt
contains one. All 20 Git branch heads were checked against the source hashes
in the run reports. The independent column for one file uses the first
admission, never a best-of or merged answer. The fault-injection demo is a
separate test, not one of these measurements.

| Task | Starting commit | Published solution.py SHA-256 |
| --- | --- | --- |
| parallel | `bb0ee4586a06417b25612f37c3a13e43c720ad02` | `b9c2a9a97e3b6303bee678c7defb1ef1011cc916da6602d575b2f5d7dc4c792f` |
| sequential | `afa4a40c101c8f5ebc17a9ad5a76a28aef1fcd86` | `775afe557ed3bdc53f956b4d09568139faf8d1c1a0c64b2e330029e26d026345` |
