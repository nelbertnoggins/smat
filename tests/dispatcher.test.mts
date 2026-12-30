import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

// Exercise the real launch handshake without running Copilot or sending a prompt.
test('the dispatcher requires ACP to confirm a pinned effort on new and restored sessions', async t => {
  const root = await mkdtemp(join(tmpdir(), 'smat-dispatcher-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  await writeFile(join(root, 'copilot'), `#!${process.execPath}
const lines = require('node:readline').createInterface({ input: process.stdin });
lines.on('line', line => {
  const { id, method } = JSON.parse(line);
  const result = {
    sessionId: 'session',
    models: { currentModelId: 'fixture', availableModels: [
      { modelId: 'fixture', _meta: { copilotEnablement: 'enabled' } }
    ] },
    configOptions: [{ id: 'reasoning_effort', currentValue: process.env.ACTUAL }]
  };
  if (method === 'initialize') {
    result.agentInfo = { version: 'test' };
    result.agentCapabilities = { loadSession: true };
  } else if (!['session/new', 'session/load'].includes(method)) process.exit(1);
  console.log(JSON.stringify({ id, result }));
});
`, { mode: 0o700 });
  for (const [actual, restore] of [['high', false], ['low', false], ['', true], ['high', true]] as const) {
    const result = spawnSync(process.execPath, [
      join(import.meta.dirname, '../smat/dispatcher.mts'), 'process', 'test', root,
      ...(restore ? ['session'] : []),
    ], {
      env: { PATH: root, SMAT_COPILOT_ARGS: '[]', COPILOT_MODEL: 'fixture',
        SMAT_EXPECTED_EFFORT: 'high', ACTUAL: actual },
      encoding: 'utf8', timeout: 5000,
    });
    if (actual === 'high') {
      assert.equal(result.status, 0, result.stderr);
      assert.deepEqual(JSON.parse(result.stdout), { sessionId: 'session' });
    } else {
      assert.equal(result.status, 1);
      assert.match(result.stderr, /Reasoning effort unavailable or changed/);
      assert.equal(result.stdout, '');
    }
  }
});
