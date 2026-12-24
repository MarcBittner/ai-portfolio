import { randomBytes } from "node:crypto";
import { DataSource } from "typeorm";
import { Lane } from "./lane.js";
import { playOrder, type Plan, type Played } from "./order.js";
import { compile } from "./sandbox.js";
import { parseRules, parseSetup } from "./sql-guard.js";
import { InputError, type CheckResult, type Job, type Mode, type ModeResult, type OrderResult, type Verdict, type Who } from "./types.js";

export const MAX_ORDERS = 400;
const MAX_MS = 25_000;

export class Engine {
  private free: Lane[] = [];
  private line: ((lane: Lane) => void)[] = [];
  private lanes: Lane[] = [];

  private constructor(private admin: DataSource) {}

  static async start(url: string, lanes = 3): Promise<Engine> {
    const admin = await new DataSource({ type: "postgres", url, poolSize: 3, poolErrorHandler: () => {} }).initialize();
    const engine = new Engine(admin);
    const run = randomBytes(4).toString("hex");
    for (let i = 0; i < lanes; i++) engine.lanes.push(await Lane.create(admin, url, `lane_${run}_${i}`));
    engine.free.push(...engine.lanes);
    return engine;
  }

  async stop(): Promise<void> {
    for (const lane of this.lanes) await lane.destroy();
    await this.admin.destroy();
  }

  async alive(): Promise<boolean> {
    return this.admin.query("SELECT 1").then(() => true, () => false);
  }

  private take(): Promise<Lane> {
    const lane = this.free.pop();
    return lane ? Promise.resolve(lane) : new Promise((ok) => this.line.push(ok));
  }

  private give(lane: Lane): void {
    const next = this.line.shift();
    if (next) next(lane);
    else this.free.push(lane);
  }

  async check(job: Job, only?: Mode[]): Promise<CheckResult> {
    const started = Date.now();
    const setup = parseSetup(job.setup);
    const rules = parseRules(job.rules);
    const compiled = compile(job.code);

    /** A lane plays a batch of orders and is then given back, so that two visitors take turns. */
    const playAll = async (plans: Omit<Plan, "compiled" | "rules">[]): Promise<Played[]> => {
      const out: Played[] = [];
      let at = 0;
      const worker = async () => {
        while (at < plans.length && Date.now() - started < MAX_MS) {
          const lane = await this.take();
          try {
            await lane.prepare(setup);
            for (let n = 0; n < 25 && at < plans.length && Date.now() - started < MAX_MS; n++) {
              const mine = at++;
              await lane.reset();
              out[mine] = await playOrder(lane, { ...plans[mine], compiled, rules });
            }
          } catch (e) {
            at = plans.length;
            throw e;
          } finally {
            this.give(lane);
          }
        }
      };
      const ended = await Promise.allSettled(Array.from({ length: Math.min(this.lanes.length, Math.ceil(plans.length / 4)) }, worker));
      const failed = ended.find((e) => e.status === "rejected");
      if (failed) throw failed.reason;
      return out.filter(Boolean);
    };

    /** Orders with the fewest switches between the two requests come first, so the first failure is the easiest to read. */
    const explore = async (A: unknown, B: unknown, starts: Who[][]): Promise<ModeResult> => {
      const results: OrderResult[] = [];
      let level = starts;
      let complete = true;
      while (level.length) {
        const room = MAX_ORDERS - results.length;
        if (level.length > room) complete = false;
        const batch = level.slice(0, room);
        const played = await playAll(batch.map((picks) => ({ inputs: { A, B }, picks })));
        if (played.length < batch.length) complete = false;
        results.push(...played.map((p) => p.result));
        if (!complete) break;
        level = played.flatMap((p, i) =>
          p.choices.flatMap((c, at) => {
            if (at < batch[i].length || !c.open) return [];
            return [[...p.choices.slice(0, at).map((x) => x.who), c.who === "A" ? "B" : "A"] as Who[]];
          }),
        );
      }
      return summarise(results, complete);
    };

    const want = (m: Mode) => !only || only.includes(m);
    const none = summarise([], true);
    const [solo] = await playAll([{ inputs: { A: job.a }, picks: [] }]);
    if (!solo) throw new InputError("Many checks are running. Try again in a moment.");
    const modes = { alone: summarise([solo.result], true), together: none, twice: none, resent: none };
    const steps = solo.result.steps;
    if (want("together")) modes.together = await explore(job.a, job.b, [["A"], ["B"]]);
    // Two equal requests: the orders that B starts are mirror images of those that A starts.
    if (want("twice")) modes.twice = await explore(job.a, job.a, [["A"]]);
    if (want("resent")) {
      const plans = Array.from({ length: steps }, (_, i) => ({ inputs: { A: job.a }, picks: [], dieAfter: i + 1 }));
      const played = await playAll(plans);
      modes.resent = summarise(played.map((p) => p.result), played.length === plans.length);
    }
    return { verdict: verdictOf(Object.values(modes)), modes, steps, ms: Date.now() - started };
  }
}

function summarise(results: OrderResult[], complete: boolean): ModeResult {
  return {
    orders: results.length,
    broken: results.filter((r) => r.broken.length).length,
    waits: results.filter((r) => r.waited).length,
    errors: results.filter((r) => r.errorCodes.length).length,
    errorCodes: [...new Set(results.flatMap((r) => r.errorCodes))].sort(),
    complete,
    example: results.find((r) => r.broken.length) ?? results.find((r) => r.errorCodes.length) ?? results.find((r) => r.waited) ?? results[0],
  };
}

export function verdictOf(modes: ModeResult[]): Verdict {
  if (modes.some((m) => m.broken)) return "broken";
  if (modes.some((m) => m.errors)) return "errors";
  return modes.every((m) => m.complete) ? "holds" : "incomplete";
}
