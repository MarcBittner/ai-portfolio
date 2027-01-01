// Asks a Claude model once for every turn of the test requests and saves the answers.
// Usage: npm run record -- build|aside   (needs the claude command; saved turns are not asked again)
import { spawn } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { promptKey, type Recordings } from "../src/agent/recorded";
import { turns, type Answer } from "../src/agent/run";
import { samplePlan } from "../src/domain/data";
import { TASKS, type Task } from "../src/evals/tasks";

const FILE = "src/agent/recordings.json";
const saved: Recordings = JSON.parse(readFileSync(FILE, "utf8"));

function ask(system: string, user: string): Promise<Answer> {
  const args = ["-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--output-format", "json",
    "--system-prompt", system, "--tools", ""];
  return new Promise((resolve, reject) => {
    const child = spawn("claude", args, { cwd: tmpdir(), timeout: 240_000 });
    let out = "";
    child.stdout.on("data", (d) => (out += d));
    child.on("close", () => {
      try {
        const r = JSON.parse(out);
        if (r.is_error) throw new Error(r.result);
        const u = r.usage;
        resolve({
          text: r.result,
          tokensIn: u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens,
          tokensOut: u.output_tokens,
        });
      } catch (e) {
        reject(new Error(`no answer: ${String(e)} ${out.slice(0, 300)}`));
      }
    });
    child.stdin.end(user);
  });
}

async function record(task: Task, sentence: boolean) {
  const loop = turns(samplePlan(), task.text, sentence);
  let step = loop.next();
  while (!step.done) {
    const { system, user } = step.value;
    const key = promptKey(system, user);
    if (!saved[key]) {
      saved[key] = await ask(system, user).catch(() => ask(system, user));
      writeFileSync(FILE, JSON.stringify(saved, null, 1) + "\n");
    }
    step = loop.next(saved[key]);
  }
  console.log(task.id, sentence ? "with" : "without", step.value.toolCalls, "calls", step.value.proposals.length, "changes");
}

const set = process.argv[2];
const queue = TASKS.filter((t) => t.set === set).flatMap((t) => [[t, false], [t, true]] as const);
Promise.all(Array.from({ length: 6 }, async () => {
  for (let job = queue.shift(); job; job = queue.shift()) await record(job[0], job[1]);
})).catch((e) => { console.error(e.message); process.exit(1); });
