import { checkGuardrails } from "./guardrails.ts";
import { Metrics } from "./metrics.ts";
import { PROFILES, classifyTask, costUsd, estimateTokens, rank } from "./models.ts";
import type { Attempt, Completer, ModelProfile, RouteRequest, RouteResult } from "./types.ts";

export interface RouterOptions {
  completers: Completer[];
  metrics: Metrics;
  upstreamBudget: number;
  maxTokensCap: number;
}

export class Router {
  private completers = new Map<string, Completer>();
  private upstreamCalls = 0;
  private visitorCalls = new Map<string, number>();

  private opts: RouterOptions;

  constructor(opts: RouterOptions) {
    this.opts = opts;
    for (const c of opts.completers) this.completers.set(c.id, c);
  }

  get metrics(): Metrics {
    return this.opts.metrics;
  }

  models(): (ModelProfile & { enabled: boolean })[] {
    return PROFILES.map((p) => ({ ...p, enabled: this.completers.has(p.id) }));
  }

  budget() {
    return { used: this.upstreamCalls, limit: this.opts.upstreamBudget };
  }

  async route(req: RouteRequest): Promise<RouteResult> {
    const started = Date.now();
    const task = req.task ?? classifyTask(req.prompt);
    const objective = req.objective ?? "cost";
    const tokens = estimateTokens(req.prompt) + 60;
    const id = this.opts.metrics.nextId();
    const base: RouteResult = {
      id,
      ok: false,
      blocked: false,
      task,
      objective,
      ranking: [],
      attempts: [],
      inTokens: 0,
      outTokens: 0,
      costUsd: 0,
      ms: 0,
    };

    const guard = checkGuardrails(req.prompt);
    if (!guard.allowed) {
      const blocked: RouteResult = { ...base, blocked: true, rule: guard.rule ?? "guardrail", ms: Date.now() - started };
      this.opts.metrics.record(blocked);
      return blocked;
    }

    const enabled = PROFILES.filter((p) => this.completers.has(p.id));
    const ranking = rank(enabled, task, objective, tokens);
    base.ranking = ranking;
    if (req.dryRun) {
      const dry: RouteResult = { ...base, ok: true, model: ranking[0]?.model, ms: Date.now() - started };
      this.opts.metrics.record(dry);
      return dry;
    }
    const visitor = (req.visitor ?? "anon").slice(0, 64);
    const broken = new Set(req.breakModels ?? []);
    const attempts: Attempt[] = [];
    const maxTokens = Math.min(req.maxTokens ?? 120, this.opts.maxTokensCap);

    for (const { model } of ranking) {
      const completer = this.completers.get(model);
      const profile = PROFILES.find((p) => p.id === model);
      if (!completer || !profile) continue;
      const t0 = Date.now();
      if (broken.has(model)) {
        attempts.push({ model, ok: false, error: "injected failure (break a provider)", ms: 0 });
        continue;
      }
      if (profile.backend !== "offline") {
        const used = this.visitorCalls.get(visitor) ?? 0;
        if (this.upstreamCalls >= this.opts.upstreamBudget || used >= 20) {
          attempts.push({ model, ok: false, error: "spend cap reached", ms: 0 });
          continue;
        }
        this.upstreamCalls++;
        this.visitorCalls.set(visitor, used + 1);
      }
      try {
        const out = await completer.complete(req.prompt, { maxTokens, visitor });
        attempts.push({ model, ok: true, ms: Date.now() - t0 });
        const result: RouteResult = {
          ...base,
          ok: true,
          attempts,
          model,
          text: out.text,
          inTokens: out.inTokens,
          outTokens: out.outTokens,
          costUsd: costUsd(profile, out.inTokens, out.outTokens),
          ms: Date.now() - started,
          ...(out.tier ? { tier: out.tier } : {}),
        };
        this.opts.metrics.record(result);
        return result;
      } catch (e) {
        attempts.push({ model, ok: false, error: e instanceof Error ? e.message.slice(0, 160) : "error", ms: Date.now() - t0 });
      }
    }
    const failed: RouteResult = { ...base, attempts, ms: Date.now() - started };
    this.opts.metrics.record(failed);
    return failed;
  }
}
