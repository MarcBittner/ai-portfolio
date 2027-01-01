// Records the assistant's turns once, with a real model, through the Claude command line.
// Each turn is one call with no tools of its own. Run: npm run record -- [build|aside|id ...]
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, writeFileSync } from 'node:fs';
import { instructions, runAgent } from '../src/agent/agent';
import { samplePlan } from '../src/core/data';
import { TASKS, type Task } from '../src/core/tasks';

const FLAGS = ['-p', '--model', 'sonnet', '--setting-sources', '', '--strict-mcp-config', '--tools', '', '--output-format', 'json'];

interface Reply {
  text: string;
  input: number;
  output: number;
}

function call(system: string, prompt: string): Promise<Reply> {
  return new Promise((resolve, reject) => {
    const child = spawn('claude', [...FLAGS, '--system-prompt', system], { cwd: '/', timeout: 180_000 });
    let out = '';
    child.stdout.on('data', (d) => (out += d));
    child.on('error', reject);
    child.on('close', () => {
      try {
        const r = JSON.parse(out);
        if (r.is_error) return reject(new Error(r.result));
        const u = r.usage;
        resolve({
          text: r.result,
          input: u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens,
          output: u.output_tokens,
        });
      } catch {
        reject(new Error(`no answer: ${out.slice(0, 200)}`));
      }
    });
    child.stdin.end(prompt);
  });
}

const sha = (s: string) => createHash('sha256').update(s).digest('hex').slice(0, 16);

async function record(task: Task, withSentence: boolean, overhead: number) {
  const file = `recordings/${task.id}-${withSentence ? 'with' : 'without'}.json`;
  if (existsSync(file)) return;
  const system = instructions(withSentence);
  const turns: { prompt: string; reply: string; input: number; output: number }[] = [];
  await runAgent(samplePlan(), task.ask, async (prompt) => {
    const r = await call(system, prompt).catch(() => call(system, prompt));
    turns.push({ prompt: sha(system + prompt), reply: r.text, input: r.input - overhead, output: r.output });
    return r.text;
  });
  writeFileSync(file, `${JSON.stringify({ task: task.id, withSentence, turns }, null, 1)}\n`);
  console.log(file, turns.length);
}

// What the command line adds to every call, measured with a near-empty one and left out of the cost.
const overhead = (await call('x', 'x')).input - 2;
console.log('overhead tokens', overhead);
writeFileSync('recordings/overhead.json', `${JSON.stringify({ tokens: overhead })}\n`);
writeFileSync('recordings/instructions-without.txt', `${instructions(false)}\n`);
writeFileSync('recordings/instructions-with.txt', `${instructions(true)}\n`);

const wanted = process.argv.slice(2);
const queue = TASKS.filter((t) => !wanted.length || wanted.includes(t.id) || wanted.includes(t.set)).flatMap((t) =>
  [false, true].map((w) => [t, w] as const),
);
await Promise.all(
  Array.from({ length: 6 }, async () => {
    for (let next = queue.shift(); next; next = queue.shift())
      await record(next[0], next[1], overhead).catch((e) => console.error(next![0].id, String(e)));
  }),
);
