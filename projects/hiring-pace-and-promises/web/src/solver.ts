import type { Plan } from "./engine/model";
import { teamSlice, type TeamPlan } from "./engine/planner";
import type { Job } from "./worker";

interface Task {
  job: Job;
  done: (t: TeamPlan) => void;
  failed: (e: Error) => void;
}

const SIZE = Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 2) - 1));
const KEEP = 300;
const known = new Map<string, Promise<TeamPlan>>();
const waiting: { key: string; task: Task }[] = [];
const running = new Map<Worker, { key: string; task: Task }>();
const idle: Worker[] = [];

function next() {
  while (waiting.length && running.size < SIZE) {
    const item = waiting.shift()!;
    const worker = idle.pop() ?? new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    running.set(worker, item);
    worker.onmessage = (e: MessageEvent<TeamPlan>) => {
      running.delete(worker);
      idle.push(worker);
      item.task.done(e.data);
      next();
    };
    worker.onerror = (e) => {
      running.delete(worker);
      worker.terminate();
      known.delete(item.key);
      item.task.failed(new Error(e.message || "It could not be loaded."));
      next();
    };
    worker.postMessage(item.task.job);
  }
}

/** Plans one team off the page's thread. A team that did not change is answered from memory. */
export function solve(plan: Plan, team: string, holdDates: boolean): Promise<TeamPlan> {
  const job: Job = { plan: teamSlice(plan, team), team, holdDates };
  const key = JSON.stringify(job);
  let answer = known.get(key);
  if (!answer) {
    answer = new Promise((done, failed) => waiting.push({ key, task: { job, done, failed } }));
    answer.catch(() => undefined);
    known.set(key, answer);
    if (known.size > KEEP) known.delete(known.keys().next().value!);
    next();
  }
  return answer;
}

/** Drops work for a plan the visitor has already changed. */
export function dropUnfinished() {
  for (const { key } of waiting.splice(0)) known.delete(key);
  for (const [worker, { key }] of running) {
    worker.terminate();
    known.delete(key);
  }
  running.clear();
}
