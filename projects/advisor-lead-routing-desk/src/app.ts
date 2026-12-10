import "reflect-metadata";
import { BadRequestException, Body, Controller, Get, Headers, HttpCode, Module, NotFoundException, Param, Post, Query, Sse } from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import type { NestExpressApplication } from "@nestjs/platform-express";
import { join } from "node:path";
import { map } from "rxjs";
import { LANGUAGES, METROS, SAMPLES } from "./domain";
import { runEval } from "./eval";
import { experiment } from "./experiment";
import { gatewayChat } from "./extract";
import { Desk, type CrmMode } from "./pipeline";

const desks = new Map<string, Desk>();

/** Each browser gets its own desk, so one visitor's faults never show up for another. */
function desk(session = "anon"): Desk {
  const id = session.slice(0, 64);
  let d = desks.get(id);
  if (!d) {
    d = new Desk();
    desks.set(id, d);
    if (desks.size > 200) desks.delete(desks.keys().next().value!);
  }
  return d;
}

@Controller()
class LeadsController {
  @Get("health")
  health() {
    return { ok: true };
  }

  @Get("api/config")
  config() {
    return { samples: SAMPLES, metros: METROS, languages: LANGUAGES, modelAvailable: Boolean(process.env.LLM_GATEWAY_URL) };
  }

  @Get("api/advisors")
  team(@Headers("x-session") session: string) {
    return desk(session).team;
  }

  @Post("api/leads")
  @HttpCode(202)
  capture(@Headers("x-session") session: string, @Body() body: any) {
    const text = typeof body?.text === "string" ? body.text.trim() : "";
    if (text.length < 10 || text.length > 1200) throw new BadRequestException("text must be 10 to 1200 characters");
    if (!METROS.includes(body.metro)) throw new BadRequestException("unknown metro");
    if (!LANGUAGES.includes(body.language)) throw new BadRequestException("unknown language");
    const crm: CrmMode = ["healthy", "flaky", "down"].includes(body.crm) ? body.crm : "healthy";
    const { lead, duplicate } = desk(session).capture(
      { text, metro: body.metro, language: body.language },
      { crm, strategy: body.bestFit ? "best-fit" : "least-loaded", chat: body.useModel ? gatewayChat : null },
    );
    return { id: lead.id, duplicate };
  }

  @Sse("api/leads/:id/events")
  events(@Param("id") id: string, @Query("session") session: string) {
    const lead = desk(session).leads.get(id);
    if (!lead) throw new NotFoundException("unknown lead");
    return lead.stream.pipe(map((e) => ({ data: { ...e, status: lead.status } })));
  }

  @Post("api/leads/:id/replay")
  @HttpCode(202)
  replay(@Headers("x-session") session: string, @Param("id") id: string) {
    const d = desk(session);
    if (d.leads.get(id)?.status !== "dead-letter") throw new NotFoundException("nothing to replay");
    void d.replay(id);
    return { ok: true };
  }

  @Post("api/reset")
  @HttpCode(200)
  reset(@Headers("x-session") session: string) {
    desks.delete((session ?? "anon").slice(0, 64));
    return { ok: true };
  }

  @Get("api/experiment")
  experiment() {
    return experiment();
  }

  @Get("api/eval")
  eval() {
    return runEval();
  }
}

@Module({ controllers: [LeadsController] })
class AppModule {}

export async function createApp() {
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ["error", "warn"] });
  app.useStaticAssets(join(__dirname, "..", "web"));
  return app;
}
