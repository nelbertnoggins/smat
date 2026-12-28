# Selected Agensh components

Source: [microsoft/Agensh at b1b4a11e67d5dae759240b56c2babbbbf1344f73](https://github.com/microsoft/Agensh/tree/b1b4a11e67d5dae759240b56c2babbbbf1344f73), [MIT license](LICENSE).

- `core/board-service/gquery.py` → `gquery.py` (unchanged). Python standard library only. Call through `smat.board_query`; the upstream historical search route is **not** included.
- `core/mini-router/src/delivery_receipts.ts` → `delivery_receipts.ts`. Replaced a constructor parameter property with an explicit field so Node 24 can run it via native type stripping. Uses Node built-ins only. The caller must supply a trusted private directory per run/member, not a worker-writable volume.

The stage 0 compatibility tests cover query binding and restart evidence, not a board service, queue, or dispatcher. On upgrades, review the diff, update this reference and the notice, and rerun both suites.
