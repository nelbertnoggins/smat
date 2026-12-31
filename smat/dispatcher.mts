/** One ACP session and serialized turns per lease, in either deployment. */
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';

import { DeliveryReceipts } from '../third_party/agensh/delivery_receipts.ts';

const [container, version, directory, restoreId, waitId] = process.argv.slice(2);
const receipts = new DeliveryReceipts(directory);
const local = container === 'process';
const cwd = local ? process.cwd() : '/member/work';
if (!local && !/^[a-f0-9]{64}$/.test(container)) throw Error('Expected container ID');
const command = local ? JSON.parse(process.env.SMAT_COPILOT_ARGS!) :
  ['exec', '-i', container, 'python', '-I', '/opt/bridge.py', 'copilot'];
delete process.env.SMAT_COPILOT_ARGS;
const child = spawn(local ? 'copilot' : 'docker', command,
  { stdio: ['pipe', 'pipe', 'ignore'] });
// EOF can arrive during session/prompt, before the next input iteration.
let closing = false;
if (local) process.stdin.on('end', () => { closing = true; child.stdin.end(); });
const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
let id = 0;
let answer = '';
// Retain only notice evidence, never command output. A notice
// remains queued unless Copilot completes the tool and reaches a confirmed turn or wait boundary.
const notices = new Map<string, object>();
function collectNotice(update: any) {
  if (update?.sessionUpdate !== 'tool_call_update' || update.status !== 'completed' ||
      typeof update.rawOutput?.content !== 'string') return;
  try {
    const { request_id, private_notice, job_read } = JSON.parse(update.rawOutput.content);
    if (typeof request_id === 'string' && (private_notice?.event_id || job_read?.job)) {
      notices.set(request_id, { request_id, private_notice, job_read });
    }
  } catch { /* Truncated or non-JSON tool output: leave it in the inbox. */ }
}
let boundary: string | undefined;

// Accept only the controller's successful wait receipt shape, never a
// mention of the tool in assistant text, board content or a user prompt.
function waitResult(update: any): string | undefined {
  if (update?.status !== 'completed' || typeof update.rawOutput?.content !== 'string') return;
  try {
    const result = JSON.parse(update.rawOutput.content).result;
    if (Number.isSafeInteger(result?.due_at) && /^[a-f0-9]{32}$/.test(result.wait_id)) return result.wait_id;
  } catch { /* Not a tool receipt. */ }
}

async function call(method: string, params: object) {
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: ++id, method, params }) + '\n');
  for (;;) {
    const line = await lines.next();
    if (line.done) throw Error(`ACP exited during ${method}`);
    const msg = JSON.parse(line.value);
    if (msg.method === 'session/request_permission' && msg.id !== undefined) {
      child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: msg.id,
        result: { outcome: { outcome: 'cancelled' } } }) + '\n');
      continue;
    }
    if (msg.method && msg.id === undefined) {
      if (msg.method === 'session/update' && 'sessionId' in params &&
          msg.params?.sessionId !== params.sessionId) throw Error('Wrong ACP session');
      const update = msg.params?.update;
      if (local && method === 'session/prompt' && msg.method === 'session/update') collectNotice(update);
      const completed = waitResult(update);
      if (completed && method === 'session/load') boundary = completed;
      if (completed && method === 'session/prompt' && !boundary) {
        boundary = completed;
        child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'session/cancel',
          params: { sessionId: msg.params.sessionId } }) + '\n');
      }
      if (method === 'session/prompt' && update?.sessionUpdate === 'agent_message_chunk') {
        answer += update.content.text;
        if (answer.length > 8192) throw Error('Answer too large');
      }
      continue;
    }
    if (msg.id !== id || !msg.result || msg.method) throw Error(`Unexpected ACP reply to ${method}`);
    return msg.result;
  }
}

try {
  const hello = await call('initialize', { protocolVersion: 1, clientCapabilities: {} });
  if (hello.agentInfo.version !== version) throw Error('Wrong Copilot version');
  const args = { cwd, mcpServers: [] };
  let settings;
  let sessionId = restoreId;
  if (restoreId) {
    if (!hello.agentCapabilities?.loadSession) throw Error('Cannot restore session');
    settings = await call('session/load', { ...args, sessionId });
    if (waitId && boundary !== waitId) throw Error('Missing wait receipt on reload');
  } else {
    settings = await call('session/new', args);
    sessionId = settings.sessionId;
  }
  if (local) {
    const model = process.env.COPILOT_MODEL;
    const offered = settings.models?.availableModels?.find((m: any) => m.modelId === model);
    if (!offered || settings.models.currentModelId !== model ||
        offered._meta?.copilotEnablement !== 'enabled') {
      throw Error('Model unavailable, disabled or changed');
    }
    const effort = process.env.SMAT_EXPECTED_EFFORT;
    if (effort && settings.configOptions?.find((c: any) => c.id === 'reasoning_effort')?.currentValue !== effort) {
      throw Error('Reasoning effort unavailable or changed');
    }
  }
  if (!sessionId) throw Error('Missing session ID');
  console.log(JSON.stringify({ sessionId }));
  // No model traffic until the controller commits the active lease.
  for await (const line of createInterface({ input: process.stdin })) {
    const { text, batchId, seq, acknowledged } = JSON.parse(line);
    if (acknowledged) {
      await receipts.forget(batchId);
      console.log(JSON.stringify({ forgotten: batchId }));
      continue;
    }
    if (await receipts.read(batchId, [seq]) !== null) {
      console.log(JSON.stringify({ batchId, answer: null }));
      continue;
    }
    answer = '';
    notices.clear();
    boundary = undefined;
    const reply = await call('session/prompt', { sessionId, prompt: [{ type: 'text', text }] });
    if (boundary && reply.stopReason === 'cancelled') {
      console.log(JSON.stringify({ batchId, suspended: boundary, notices: [...notices.values()] }));
      break;
    }
    if (reply.stopReason !== 'end_turn' || boundary) throw Error('Incomplete turn');
    await receipts.record(batchId, [seq], Date.now());
    console.log(JSON.stringify({ batchId, answer, notices: [...notices.values()] }));
  }
} catch (err) {
  if (!closing) throw err;
} finally {
  child.stdin.end();
}
