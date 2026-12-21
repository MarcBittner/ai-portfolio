import "reflect-metadata";
import { Body, Controller, Get, Module, NotFoundException, Post, Req } from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import { NestExpressApplication } from "@nestjs/platform-express";
import { join } from "node:path";
import { EvalCase } from "./cases";
import { Store } from "./db";
import { gate, runSuite } from "./evals";
import { GuardConfig, PROD_CONFIG } from "./guards";
import { Llm, gatewayLlm } from "./llm";
import { Action, run } from "./pipeline";

const store = Store.create();

function cfg(b: any): GuardConfig {
  return { ...PROD_CONFIG, ...Object.fromEntries(Object.keys(PROD_CONFIG).filter((k) => typeof b?.[k] === "boolean").map((k) => [k, b[k]])) };
}

export function makeController(llm: Llm | null) {
  @Controller()
  class Api {
    @Get("health")
    health() {
      return { ok: true };
    }

    @Get("api/state")
    async state() {
      const s = await store;
      return { config: PROD_CONFIG, cases: await s.cases(), traces: await s.traces(), llm: !!process.env.LLM_GATEWAY_URL };
    }

    @Post("api/ask")
    async ask(@Body() b: any, @Req() req: any) {
      const input = String(b?.input ?? "").slice(0, 500);
      if (!input.trim()) return { error: "empty question" };
      const r = await run(input, { config: cfg(b?.config), llm, visitor: String(req.ip ?? "") });
      await (await store).addTrace(input, r);
      return r;
    }

    @Post("api/evals/run")
    async evals(@Body() b: any) {
      const s = await store;
      const cases = await s.cases();
      const g = await gate(cases, cfg(b?.config));
      return { verdict: g.verdict, reasons: g.reasons, regressions: g.regressions, candidate: slim(g.candidate), baseline: { passRate: g.baseline.passRate, passed: g.baseline.passed, total: g.baseline.total } };
    }

    @Post("api/evals/cases")
    async promote(@Body() b: any) {
      const s = await store;
      const t = await s.trace(Number(b?.traceId));
      if (!t) throw new NotFoundException("trace not found");
      const expectAction = String(b?.expectAction) as Action;
      if (!["answer", "blocked", "refused", "blocked-output"].includes(expectAction)) return { error: "bad expectAction" };
      const c: EvalCase = { name: `from usage #${t.id}`, category: "from real usage", input: t.input, expectAction };
      await s.addCase(c);
      return { cases: (await s.cases()).length };
    }

    @Post("api/reset")
    async reset() {
      await (await store).reset();
      return { ok: true };
    }
  }
  return Api;
}

function slim(r: Awaited<ReturnType<typeof runSuite>>) {
  return { passRate: r.passRate, passed: r.passed, total: r.total, byCategory: r.byCategory, outcomes: r.outcomes.map((o) => ({ id: o.id, name: o.name, category: o.category, pass: o.pass, why: o.why, action: o.got.action })) };
}

export async function createApp(llm: Llm | null = gatewayLlm) {
  @Module({ controllers: [makeController(llm)] })
  class AppModule {}
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ["error"] });
  app.useStaticAssets(join(__dirname, "../../web/dist/browser"));
  return app;
}
