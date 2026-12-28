import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test, type TestContext } from 'node:test';
import { DeliveryReceipts } from '../third_party/agensh/delivery_receipts.ts';

async function fixture(t: TestContext) {
  const root = await mkdtemp(join(tmpdir(), 'smat-receipts-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const path = join(root, 'run1', 'memberA');
  return { root, path, batch: randomUUID(), receipts: new DeliveryReceipts(path) };
}

test('recover only completed batches for the same member after restart', async t => {
  const { root, path, batch, receipts } = await fixture(t);
  assert.equal(await receipts.read(batch, [4, 5]), null);
  await receipts.record(batch, [5, 4], 1000);
  const restarted = new DeliveryReceipts(path);
  assert.equal(await restarted.read(batch, [4, 5]), 1000);
  await assert.rejects(restarted.read(batch, [4]), /does not match/);
  for (const other of [join(root, 'run1', 'memberB'), join(root, 'run2', 'memberA')]) {
    assert.equal(await new DeliveryReceipts(other).read(batch, [4, 5]), null);
  }
  await restarted.forget(batch);
  assert.equal(await restarted.read(batch, [4, 5]), null);
});

test('invalid or corrupted completion evidence never counts as delivery', async t => {
  const { path, batch, receipts } = await fixture(t);
  await assert.rejects(receipts.record(batch, [], 1), /event IDs/);
  await assert.rejects(receipts.read('not-a-batch', [1]), /delivery ID/);
  await receipts.record(batch, [1], 1);
  await writeFile(join(path, `${batch}.json`), '{');
  await assert.rejects(receipts.read(batch, [1]), SyntaxError);
});
