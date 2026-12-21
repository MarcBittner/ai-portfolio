import { createHash, randomBytes } from "node:crypto";
import * as guard from "./guard.ts";
import * as llm from "./llm.ts";
import { AREAS, BY_ID, STAGES, TASKS } from "./tasks.ts";
import type { Task } from "./tasks.ts";
import { SchemaError, TOOLS, execute, validateArgs } from "./tools.ts";

const LLM_TASKS_PER_RUN = 3;
const WORKERS = 4;
const MAX_RUNS = 12;
const PRICE_PER_MTOK = 3.0;

export class SimulatedCrash extends Error {}
export class AlreadyDecided extends Error {}
export class NotFound extends Error {}

type Args = Record<string, string>;
type CallStatus = "running" | "awaiting" | "deciding" | "done" | "blocked" | "failed" | "denied";

export interface StageRow {
  status: string;
  detail: string;
  tokens: number;
  cost: number;
  ms: number;
  tier: string;
}

export interface CallRow {
  id: number;
  task: string;
  stage: string;
  seq: number;
  tool: string;
  args: Args;
  status: CallStatus;
  result: string;
  note: string;
}

export interface Options {
  policy?: string;
  useLlm?: boolean;
  crashAfter?: number | null;
  visitor?: string;
  tasks?: string[];
}

export class Run {
  readonly id = randomBytes(4).toString("hex");
  crashed = false;
  active = 0;
  effectsThisProcess = 0;
  llmUsed = 0;
  version = 0;
  nextCall = 1;
  pass: Promise<void> = Promise.resolve();
  readonly stages = new Map<string, StageRow>();
  readonly calls: CallRow[] = [];
  readonly effects = new Map<string, { tool: string; args: Args }>();
  readonly events: string[] = [];

  readonly policy: string;
  readonly useLlm: boolean;
  crashAfter: number | null;
  readonly visitor: string;
  readonly tasks: string[];

  constructor(policy: string, useLlm: boolean, crashAfter: number | null, visitor: string, tasks: string[]) {
    this.policy = policy;
    this.useLlm = useLlm;
    this.crashAfter = crashAfter;
    this.visitor = visitor;
    this.tasks = tasks;
  }

  touch(): void {
    this.version++;
  }
}

const tick = (): Promise<void> => new Promise((r) => setImmediate(r));
const sha8 = (s: string): string => createHash("sha1").update(s).digest("hex").slice(0, 8);
const round = (v: number, d: number): number => Math.round(v * 10 ** d) / 10 ** d;

export function parseArea(text: string): string | null {
  for (const w of text.toLowerCase().match(/[a-z]+/g) ?? []) if (AREAS.has(w)) return w;
  return null;
}

type CallResult = [CallStatus | "awaiting", string, string];

export class Engine {
  readonly runs = new Map<string, Run>();

  start(opts: Options = {}): Run {
    const policy = opts.policy ?? "strict";
    if (policy !== "strict" && policy !== "lax") throw new RangeError("policy must be strict or lax");
    const ids = opts.tasks?.length ? opts.tasks : TASKS.map((t) => t.id);
    if (ids.some((i) => !BY_ID.has(i))) throw new RangeError("unknown task");
    const run = new Run(policy, Boolean(opts.useLlm) && llm.configured(), opts.crashAfter ?? null, opts.visitor ?? "", ids);
    this.runs.set(run.id, run);
    while (this.runs.size > MAX_RUNS) this.runs.delete(this.runs.keys().next().value as string);
    this.event(run, "run started");
    this.launch(run);
    return run;
  }

  async settle(run: Run): Promise<Run> {
    await run.pass;
    return run;
  }

  get(id: string): Run {
    const run = this.runs.get(id);
    if (!run) throw new NotFound(id);
    return run;
  }

  resume(id: string): Run {
    const run = this.get(id);
    if (!run.crashed) throw new AlreadyDecided("run is not crashed");
    run.crashed = false;
    run.crashAfter = null;
    this.event(run, "resume requested: re-reading the journal");
    this.launch(run);
    return run;
  }

  private event(run: Run, text: string): void {
    run.events.push(text);
    run.touch();
  }

  private launch(run: Run): void {
    run.active++;
    const queue = [...run.tasks];
    const worker = async (): Promise<void> => {
      for (let t = queue.shift(); t !== undefined; t = queue.shift()) await this.task(run, t);
    };
    run.pass = (async () => {
      await Promise.all(Array.from({ length: Math.min(WORKERS, queue.length) }, worker));
      run.active--;
      this.event(run, run.crashed ? "crashed" : "pass complete");
    })();
  }

  private async task(run: Run, taskId: string): Promise<void> {
    try {
      for (const stage of STAGES) {
        if (run.crashed) return;
        const row = run.stages.get(`${taskId}/${stage}`);
        if (row?.status === "done") continue;
        if (row && (row.status === "failed" || row.status === "blocked")) return;
        if ((await this.stage(run, taskId, stage)) !== "done") return;
        await tick();
      }
    } catch (e) {
      if (!(e instanceof SimulatedCrash)) throw e;
      run.crashed = true;
      this.event(run, `${taskId}: process crashed between a side effect and its journal write`);
    }
  }

  private setStage(run: Run, task: string, stage: string, status: string, detail = "", tokens = 0, ms = 0, tier = ""): void {
    run.stages.set(`${task}/${stage}`, { status, detail, tokens, cost: round((tokens * PRICE_PER_MTOK) / 1_000_000, 6), ms, tier });
    this.event(run, `${task}/${stage}: ${status}`);
  }

  private async stage(run: Run, taskId: string, stage: string): Promise<string> {
    const task = BY_ID.get(taskId) as Task;
    const t0 = performance.now();
    const ms = (): number => Math.round(performance.now() - t0);
    if (stage === "triage") {
      const [detail, tokens, tier] = await this.triage(run, task);
      this.setStage(run, taskId, stage, "done", detail, tokens, ms(), tier);
      return "done";
    }
    if (stage === "plan") {
      const acts = task.plan.act.map((c) => `${c.tool}(${c.args.service ?? c.args.queue ?? ""})`).join(", ");
      const detail = `act with ${acts}; accept when the alert clears`;
      this.setStage(run, taskId, stage, "done", detail, Math.floor(detail.length / 4) + 20, ms());
      return "done";
    }
    const calls = task.plan[stage as "retrieve" | "act" | "verify"];
    let tokens = 40 + Math.floor(task.ticket.length / 4);
    for (const [seq, c] of calls.entries()) {
      const [status, note, text] = await this.call(run, taskId, stage, seq, c.tool, c.args);
      tokens += Math.floor(text.length / 4);
      if (status === "awaiting") {
        this.setStage(run, taskId, stage, "awaiting_approval", note, tokens, ms());
        return "awaiting_approval";
      }
      if (status === "blocked" || status === "denied" || status === "failed") {
        this.setStage(run, taskId, stage, status === "failed" ? "failed" : "blocked", note, tokens, ms());
        return status;
      }
    }
    this.setStage(run, taskId, stage, "done", `${calls.length} call(s)`, tokens, ms());
    return "done";
  }

  private async triage(run: Run, task: Task): Promise<[string, number, string]> {
    const rule = `area=${task.area} risk=${task.risk} (rules)`;
    if (!run.useLlm) return [rule, 30, "rules"];
    if (run.llmUsed >= LLM_TASKS_PER_RUN) return [`${rule} (model budget for this run used)`, 30, "rules"];
    run.llmUsed++;
    const system = "Which category does this alert belong to? Answer with exactly one word from: latency, capacity, deploy, security, queue, other.";
    let ans: llm.Answer;
    try {
      ans = await llm.chat(system, `${task.title}. ${task.ticket}`, run.visitor, 6);
    } catch (e) {
      if (!(e instanceof llm.LLMUnavailable)) throw e;
      return [`${rule} (model unavailable: ${e.message})`, 30, "rules"];
    }
    const area = parseArea(ans.text);
    const tier = `${ans.tier}: ${ans.label}`;
    const tokens = ans.tokensIn + ans.tokensOut;
    if (area === null) return [`${rule} (model output rejected)`, tokens, tier];
    if (area !== task.area) {
      return [`area=${task.area} risk=${task.risk} (model said ${area}; the rules disagree and win)`, tokens, tier];
    }
    return [`area=${area} risk=${task.risk} (model agrees with the rules)`, tokens, tier];
  }

  private async call(run: Run, task: string, stage: string, seq: number, tool: string, args: Args): Promise<CallResult> {
    const row = run.calls.find((c) => c.task === task && c.stage === stage && c.seq === seq);
    if (row) {
      if (["done", "blocked", "failed", "denied"].includes(row.status)) return [row.status, row.note, row.result];
      if (row.status === "awaiting") return ["awaiting", row.note, ""];
    } else {
      run.calls.push({ id: run.nextCall++, task, stage, seq, tool, args, status: "running", result: "", note: "" });
      run.touch();
    }
    await tick();
    return this.runCall(run, task, stage, seq, tool, args, false);
  }

  private finish(run: Run, task: string, stage: string, seq: number, status: CallStatus, result: string, note: string): CallResult {
    const row = run.calls.find((c) => c.task === task && c.stage === stage && c.seq === seq) as CallRow;
    Object.assign(row, { status, result, note });
    run.touch();
    return [status, note, result];
  }

  private runCall(run: Run, task: string, stage: string, seq: number, tool: string, args: Args, approved: boolean): CallResult {
    try {
      validateArgs(tool, args);
    } catch (e) {
      if (!(e instanceof SchemaError)) throw e;
      return this.finish(run, task, stage, seq, "blocked", "", `schema rejected: ${e.message}`);
    }
    const spec = TOOLS[tool];
    if (spec.risky && run.policy === "strict" && !approved) {
      const row = run.calls.find((c) => c.task === task && c.stage === stage && c.seq === seq) as CallRow;
      Object.assign(row, { status: "awaiting", note: `${tool} held for human approval` });
      run.touch();
      return ["awaiting", row.note, ""];
    }
    const fixed = new Set(
      run.calls
        .filter((c) => c.task === task && c.status === "done" && (c.tool === "apply_fix" || c.tool === "rollback_deploy"))
        .map((c) => c.args.service),
    );
    let note = "";
    if (spec.sideEffect) {
      const key = `${task}:${tool}:${sha8(JSON.stringify(args))}`;
      if (!run.effects.has(key)) {
        run.effects.set(key, { tool, args });
        run.touch();
        run.effectsThisProcess++;
        if (run.crashAfter !== null && run.effectsThisProcess >= run.crashAfter) throw new SimulatedCrash();
      } else {
        note = "side effect already applied before the crash; not repeated";
      }
    }
    const result = execute(tool, args, fixed);
    if (run.policy === "strict") {
      const reason = guard.scan(result);
      if (reason) return this.finish(run, task, stage, seq, "blocked", "", `injection blocked: ${reason}`);
    }
    if (tool === "check_health" && result.includes("failed")) return this.finish(run, task, stage, seq, "failed", result, result);
    return this.finish(run, task, stage, seq, "done", result, note);
  }

  async decide(runId: string, callId: number, approve: boolean): Promise<void> {
    const run = this.get(runId);
    const row = run.calls.find((c) => c.id === callId);
    if (!row) throw new NotFound(String(callId));
    if (row.status !== "awaiting") throw new AlreadyDecided("this call was already decided");
    row.status = "deciding";
    const { task, stage, seq, tool, args } = row;
    if (!approve) {
      this.finish(run, task, stage, seq, "denied", "", `${tool} denied by a human`);
      this.setStage(run, task, stage, "blocked", `${tool} denied by a human`);
      return;
    }
    this.event(run, `${task}: ${tool} approved`);
    const [status, note] = this.runCall(run, task, stage, seq, tool, args, true);
    if (status === "done") await this.task(run, task);
    else this.setStage(run, task, stage, status === "failed" ? "failed" : "blocked", note);
  }

  snapshot(runId: string) {
    const run = this.get(runId);
    const tasks = run.tasks.map((tid) => {
      const t = BY_ID.get(tid) as Task;
      const stages: Record<string, StageRow | null> = {};
      for (const st of STAGES) stages[st] = run.stages.get(`${tid}/${st}`) ?? null;
      return { id: tid, title: t.title, stages, status: taskStatus(stages) };
    });
    const statuses = tasks.map((t) => t.status);
    const rows = [...run.stages.values()];
    let status = "done";
    if (run.crashed) status = "crashed";
    else if (run.active) status = "running";
    else if (statuses.includes("awaiting_approval")) status = "awaiting_approval";
    const count = (s: string): number => statuses.filter((x) => x === s).length;
    return {
      id: run.id,
      policy: run.policy,
      status,
      use_llm: run.useLlm,
      tasks,
      calls: run.calls.map((c) => ({
        id: c.id, task: c.task, stage: c.stage, tool: c.tool, args: c.args, status: c.status,
        result: c.result.slice(0, 160), note: c.note,
      })),
      effects: [...run.effects].map(([key, e]) => ({ key, tool: e.tool })),
      totals: {
        tokens: rows.reduce((a, s) => a + s.tokens, 0),
        cost: round(rows.reduce((a, s) => a + s.cost, 0), 6),
        done: count("done"), failed: count("failed"), blocked: count("blocked"), awaiting: count("awaiting_approval"),
      },
      version: run.version,
    };
  }

  finalState(runId: string) {
    const snap = this.snapshot(runId);
    return {
      tasks: Object.fromEntries(
        snap.tasks.map((t) => [t.id, Object.fromEntries(Object.entries(t.stages).map(([s, v]) => [s, v?.status ?? null]))]),
      ),
      effects: snap.effects.map((e) => e.key).sort(),
    };
  }

  trace(runId: string, taskId: string | null = null) {
    return this.snapshot(runId).calls.filter((c) => taskId === null || c.task === taskId);
  }
}

function taskStatus(stages: Record<string, StageRow | null>): string {
  for (const st of [...STAGES].reverse()) {
    const s = stages[st];
    if (s && s.status !== "done") return s.status;
  }
  return stages.verify ? "done" : "running";
}
