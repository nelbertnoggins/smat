import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { test } from 'node:test';

// A local ACP stand-in. No Copilot login or model calls.
async function fixture(t: import('node:test').TestContext) {
  const root = await mkdtemp(join(tmpdir(), 'smat-dispatcher-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  await writeFile(join(root, 'copilot'), `#!${process.execPath}
const lines = require('node:readline').createInterface({ input: process.stdin });
lines.on('line', line => {
  const { id, method, params } = JSON.parse(line);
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
  } else if (method === 'session/prompt' || method === 'session/load') {
    function emit(request_id, status = 'completed', sessionUpdate = 'tool_call_update') {
      const content = JSON.stringify({ request_id, result: 'not part of a notice',
        ...(request_id === 'job' ? { job_read: { job: 'id', epoch: 1 } } :
          { private_notice: { event_id: request_id, text: 'PRIVATE' } }) });
      const update = { sessionUpdate, status, rawOutput: { content } };
      console.log(JSON.stringify({ method: 'session/update', params: { sessionId: 'session', update } }));
    }
    if (method === 'session/load') emit('historical');
    else if (params.prompt[0].text === 'first') {
      emit('failed', 'failed');
      emit('not-tool', 'completed', 'agent_thought_chunk');
      emit('one'); emit('one'); emit('two'); emit('job');
    }
    result.stopReason = 'end_turn';
  } else if (method !== 'session/new') process.exit(1);
  console.log(JSON.stringify({ id, result }));
});
`, { mode: 0o700 });
  return root;
}

test('the dispatcher requires ACP to confirm a pinned effort on new and restored sessions', async t => {
  const root = await fixture(t);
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

test('send only this prompt’s completed notices and keep private text out of receipts',
  { timeout: 5000 }, async t => {
    const root = await fixture(t);
    const proc = spawn(process.execPath, [
      join(import.meta.dirname, '../smat/dispatcher.mts'), 'process', 'test', root, 'session',
    ], { env: { PATH: root, SMAT_COPILOT_ARGS: '[]', COPILOT_MODEL: 'fixture' } });
    t.after(() => { proc.stdin.end(); });
    const lines = createInterface({ input: proc.stdout })[Symbol.asyncIterator]();
    const read = async () => JSON.parse((await lines.next()).value);
    assert.deepEqual(await read(), { sessionId: 'session' });
    for (const [i, text] of ['first', 'second'].entries()) {
      const batchId = `00000000-0000-0000-0000-00000000000${i}`;
      proc.stdin.write(JSON.stringify({ batchId, text, seq: i + 1 }) + '\n');
      const notices: object[] = (i ? [] : ['one', 'two']).map(request_id => ({
        request_id, private_notice: { event_id: request_id, text: 'PRIVATE' },
      }));
      if (!i) notices.push({ request_id: 'job', job_read: { job: 'id', epoch: 1 } });
      assert.deepEqual(await read(), { batchId, answer: '', notices });
      assert.doesNotMatch(await readFile(join(root, batchId + '.json'), 'utf8'), /PRIVATE/);
    }
  });
