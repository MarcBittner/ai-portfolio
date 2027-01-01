// Plays recorded turns back through the same loop, so the tools run against the plan again.
// A turn is used only when instructions, request, plan and tool results are what they were.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { samplePlan } from '../core/data';
import type { Task } from '../core/tasks';
import { instructions, runAgent, type Outcome } from './agent';

export interface Turn {
  prompt: string;
  reply: string;
  input: number;
  output: number;
}

export interface Run extends Outcome {
  toolCalls: number;
  inputTokens: number;
  outputTokens: number;
}

export const fingerprint = (system: string, prompt: string) =>
  createHash('sha256').update(system + prompt).digest('hex').slice(0, 16);

export function loadTurns(dir: string, task: Task, withSentence: boolean): Turn[] {
  const file = join(dir, `${task.id}-${withSentence ? 'with' : 'without'}.json`);
  return JSON.parse(readFileSync(file, 'utf8')).turns;
}

export async function replay(turns: Turn[], task: Task, withSentence: boolean): Promise<Run> {
  const system = instructions(withSentence);
  let used = 0;
  const outcome = await runAgent(samplePlan(), task.ask, async (prompt, i) => {
    const t = turns[i];
    if (!t) return null;
    if (t.prompt !== fingerprint(system, prompt))
      throw new Error(`The recorded answer for ${task.id} was made for another plan or other instructions.`);
    used++;
    return t.reply;
  });
  if (used !== turns.length) throw new Error(`The recording for ${task.id} has turns left over.`);
  return {
    ...outcome,
    toolCalls: outcome.steps.flat().length,
    inputTokens: turns.reduce((n, t) => n + t.input, 0),
    outputTokens: turns.reduce((n, t) => n + t.output, 0),
  };
}
