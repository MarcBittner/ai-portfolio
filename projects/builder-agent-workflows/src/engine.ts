export type Fault = 'none' | 'flaky' | 'outage' | 'bad-change';
export type StepState = 'waiting' | 'running' | 'retrying' | 'needs-approval' | 'done' | 'failed' | 'skipped';
export type RunState = 'running' | 'needs-approval' | 'succeeded' | 'dead-letter' | 'rolled-back' | 'rejected';

export interface ToolContext {
  service: string;
  fault: Fault;
  attempt: number;
  data: Record<string, number | string>;
}

/** Thrown for a fault worth retrying, such as a timeout. */
export class TransientError extends Error {}
/** Thrown when the change itself is wrong: retrying cannot help, so the run is undone. */
export class BadChangeError extends Error {}

export interface Step {
  id: string;
  title: string;
  needs: string[];
  needsApproval?: boolean;
  run: (ctx: ToolContext) => string;
}

export interface Workflow {
  id: string;
  title: string;
  goal: string;
  steps: Step[];
  undo: { title: string; run: (ctx: ToolContext) => string };
}

export interface StepView {
  id: string;
  title: string;
  needs: string[];
  state: StepState;
  attempts: number;
  note: string;
}

export interface Run {
  id: string;
  workflow: string;
  workflowTitle: string;
  service: string;
  fault: Fault;
  key: string;
  state: RunState;
  steps: StepView[];
  log: string[];
  data: Record<string, number | string>;
}

export interface EngineOptions {
  maxAttempts?: number;
  baseDelayMs?: number;
  stepMs?: number;
  maxRuns?: number;
  sleep?: (ms: number) => Promise<void>;
}

const realSleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

export class Engine {
  private runs = new Map<string, Run>();
  private byKey = new Map<string, string>();
  private active = new Map<string, Promise<void>>();
  private seq = 0;
  private retries = 0;
  private duplicates = 0;
  private readonly opts: Required<EngineOptions>;

  constructor(private readonly workflows: Workflow[], options: EngineOptions = {}) {
    this.opts = { maxAttempts: 4, baseDelayMs: 500, stepMs: 700, maxRuns: 40, sleep: realSleep, ...options };
  }

  catalog() {
    return this.workflows.map((w) => ({ id: w.id, title: w.title, goal: w.goal }));
  }

  list(): Run[] {
    return [...this.runs.values()].reverse();
  }

  get(id: string): Run | undefined {
    return this.runs.get(id);
  }

  metrics() {
    const all = this.list();
    const count = (s: RunState) => all.filter((r) => r.state === s).length;
    return {
      runs: all.length,
      succeeded: count('succeeded'),
      awaitingApproval: count('needs-approval'),
      deadLetter: count('dead-letter'),
      rolledBack: count('rolled-back'),
      retries: this.retries,
      duplicatesIgnored: this.duplicates,
    };
  }

  reset(): void {
    this.runs.clear();
    this.byKey.clear();
    this.active.clear();
    this.seq = 0;
    this.retries = 0;
    this.duplicates = 0;
  }

  /** The same key returns the first run, so a redelivered request never ships twice. */
  submit(workflowId: string, service: string, fault: Fault, key: string): { run: Run; duplicate: boolean } {
    const workflow = this.workflow(workflowId);
    const existing = this.runs.get(this.byKey.get(key) ?? '');
    if (existing) {
      this.duplicates++;
      existing.log.push(`request with key ${key} received again: ignored`);
      return { run: existing, duplicate: true };
    }
    const run: Run = {
      id: `run-${++this.seq}`,
      workflow: workflow.id,
      workflowTitle: workflow.title,
      service,
      fault,
      key,
      state: 'running',
      steps: workflow.steps.map((s) => ({ id: s.id, title: s.title, needs: s.needs, state: 'waiting', attempts: 0, note: '' })),
      log: [`accepted with key ${key}`],
      data: {},
    };
    this.runs.set(run.id, run);
    this.byKey.set(key, run.id);
    this.trim();
    this.start(run);
    return { run, duplicate: false };
  }

  approve(id: string, approve: boolean): Run {
    const run = this.require(id);
    const gate = run.steps.find((s) => s.state === 'needs-approval');
    if (run.state !== 'needs-approval' || !gate) throw new Error('this run is not waiting for approval');
    if (!approve) {
      run.log.push(`rejected at "${gate.title}"`);
      this.skipRest(run);
      this.undo(run, 'rejected');
      return run;
    }
    run.log.push(`approved "${gate.title}"`);
    gate.state = 'waiting';
    gate.note = 'approved';
    run.state = 'running';
    this.start(run);
    return run;
  }

  /** Replays a dead-lettered run from the failed step; finished steps are not repeated. */
  replay(id: string): Run {
    const run = this.require(id);
    if (run.state !== 'dead-letter') throw new Error('only a dead-lettered run can be replayed');
    for (const s of run.steps) {
      if (s.state === 'failed' || s.state === 'skipped') {
        s.state = 'waiting';
        s.attempts = 0;
        s.note = '';
      }
    }
    run.fault = 'none';
    run.state = 'running';
    run.log.push('replayed from the dead-letter queue after the dependency recovered');
    this.start(run);
    return run;
  }

  async settled(id: string): Promise<void> {
    await this.active.get(id);
  }

  private workflow(id: string): Workflow {
    const w = this.workflows.find((x) => x.id === id);
    if (!w) throw new Error(`unknown workflow ${id}`);
    return w;
  }

  private require(id: string): Run {
    const run = this.runs.get(id);
    if (!run) throw new Error(`no such run ${id}`);
    return run;
  }

  private trim(): void {
    for (const [id, run] of this.runs) {
      if (this.runs.size <= this.opts.maxRuns) return;
      if (run.state === 'running') continue;
      this.runs.delete(id);
      this.byKey.delete(run.key);
    }
  }

  private start(run: Run): void {
    this.active.set(run.id, this.drive(run));
  }

  private async drive(run: Run): Promise<void> {
    const workflow = this.workflow(run.workflow);
    while (run.state === 'running' && this.runs.get(run.id) === run) {
      const done = new Set(run.steps.filter((s) => s.state === 'done').map((s) => s.id));
      const ready = run.steps.filter((s) => s.state === 'waiting' && s.needs.every((n) => done.has(n)));
      if (ready.length === 0) {
        run.state = 'succeeded';
        run.log.push('all steps finished');
        return;
      }
      const gated = ready.find((v) => workflow.steps.find((s) => s.id === v.id)?.needsApproval && v.note !== 'approved');
      if (gated && ready.length === 1) {
        gated.state = 'needs-approval';
        run.state = 'needs-approval';
        run.log.push(`paused before "${gated.title}" until a person approves`);
        return;
      }
      await Promise.all(ready.filter((v) => v !== gated).map((v) => this.execute(run, workflow, v)));
    }
  }

  private async execute(run: Run, workflow: Workflow, view: StepView): Promise<void> {
    const step = workflow.steps.find((s) => s.id === view.id)!;
    while (run.state === 'running') {
      view.state = 'running';
      view.attempts++;
      await this.opts.sleep(this.opts.stepMs);
      if (run.state !== 'running') break;
      try {
        view.note = step.run({ service: run.service, fault: run.fault, attempt: view.attempts, data: run.data });
        view.state = 'done';
        run.log.push(`${view.title}: ${view.note}`);
        return;
      } catch (err) {
        const message = (err as Error).message;
        view.note = message;
        run.log.push(`${view.title}: attempt ${view.attempts} failed, ${message}`);
        if (err instanceof TransientError && view.attempts < this.opts.maxAttempts) {
          view.state = 'retrying';
          this.retries++;
          const wait = this.opts.baseDelayMs * 2 ** (view.attempts - 1);
          run.log.push(`retrying in ${wait} ms`);
          await this.opts.sleep(wait);
          continue;
        }
        view.state = 'failed';
        this.skipRest(run);
        if (err instanceof BadChangeError) this.undo(run, 'rolled-back');
        else {
          run.state = 'dead-letter';
          run.log.push('moved to the dead-letter queue for a person to replay');
        }
        return;
      }
    }
    // A sibling step ended the run while this one was in flight.
    if (view.state === 'running' || view.state === 'retrying') view.state = 'skipped';
  }

  private skipRest(run: Run): void {
    for (const s of run.steps) if (s.state === 'waiting' || s.state === 'needs-approval') s.state = 'skipped';
  }

  private undo(run: Run, state: RunState): void {
    const { undo } = this.workflow(run.workflow);
    const note = undo.run({ service: run.service, fault: run.fault, attempt: 1, data: run.data });
    run.log.push(`${undo.title}: ${note}`);
    run.state = state;
  }
}
