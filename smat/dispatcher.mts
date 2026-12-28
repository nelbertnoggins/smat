/** Trusted host adapter. One ACP session, one serialized turn for Stage 1. */
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';

const [container, version] = process.argv.slice(2);
if (!/^[a-f0-9]{64}$/.test(container)) throw Error('Expected container ID');
const child = spawn('docker', ['exec', '-i', container, 'python', '-I', '/opt/bridge.py', 'copilot'],
  { stdio: ['pipe', 'pipe', 'ignore'] });
const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
let id = 0;
let answer = '';
async function call(method: string, params: object) {
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: ++id, method, params }) + '\n');
  for (;;) {
    const line = await lines.next();
    if (line.done) throw Error(`ACP exited during ${method}`);
    const msg = JSON.parse(line.value);
    if (msg.method && msg.id === undefined) {
      const update = msg.params?.update;
      if (update?.sessionUpdate === 'agent_message_chunk') {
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
  const { sessionId } = await call('session/new', { cwd: '/member/work', mcpServers: [] });
  if (!sessionId) throw Error('Missing session ID');
  console.log(JSON.stringify({ sessionId }));
  // No model traffic until the controller commits the active lease.
  for await (const line of createInterface({ input: process.stdin })) {
    const text = JSON.parse(line).goal;
    const reply = await call('session/prompt', { sessionId, prompt: [{ type: 'text', text }] });
    if (reply.stopReason !== 'end_turn') throw Error('Incomplete turn');
    console.log(JSON.stringify({ answer }));
    break;
  }
} finally {
  child.stdin.end();
}
