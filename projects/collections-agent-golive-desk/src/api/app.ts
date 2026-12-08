import "reflect-metadata";
import { BadRequestException, Body, Controller, Get, HttpException, Module, NotFoundException, Param, Post, Query, Req } from "@nestjs/common";
import { CommandBus, CqrsModule, QueryBus } from "@nestjs/cqrs";
import { NestFactory } from "@nestjs/core";
import type { NestExpressApplication } from "@nestjs/platform-express";
import type { Client } from "@temporalio/client";
import path from "node:path";
import { z, ZodType } from "zod";
import { CHANGES, SHIPPED } from "../agent/policy";
import { agentToken } from "../core/auth";
import { coreLookup } from "../core/legacy";
import { gate } from "../evals/golden";
import { connectCore } from "../mcp";
import { GetCase, GetCaseHandler, MemberSpeaks, MemberSpeaksHandler, StartCall, StartCallHandler, TEMPORAL } from "./cases";

const startBody = z.strictObject({
  tenant: z.enum(["harbor", "pinecrest"]),
  memberId: z.string().regex(/^[A-Z]{2}\d{6}$/),
  hour: z.number().int().min(0).max(23),
  useModel: z.boolean(),
});
const sayBody = z.strictObject({ text: z.string().trim().min(1).max(300) });
const changeName = z.enum(Object.keys(CHANGES) as [string, ...string[]]);
const caseId = z.string().regex(/^case-[0-9a-f-]{36}$/);

function parse<T>(schema: ZodType<T>, value: unknown): T {
  const r = schema.safeParse(value);
  if (!r.success) throw new BadRequestException(r.error.issues.map((i) => `${i.path.join(".") || "value"}: ${i.message}`).join("; "));
  return r.data;
}

const hits = new Map<string, number[]>();
function limit(ip: string) {
  const now = Date.now();
  const recent = (hits.get(ip) ?? []).filter((t) => now - t < 60_000);
  if (recent.length >= 40) throw new HttpException("too many requests; wait a minute", 429);
  if (hits.size > 5000) hits.clear();
  hits.set(ip, [...recent, now]);
}
type Req_ = { headers: Record<string, string | undefined>; ip?: string };
const visitor = (r: Req_) => r.headers["x-forwarded-for"]?.split(",").pop()?.trim() || r.ip || "anon";

@Controller()
class ApiController {
  constructor(private readonly commands: CommandBus, private readonly queries: QueryBus) {}

  @Get("health")
  health() { return { status: "ok", model: process.env.LLM_GATEWAY_URL ? "gateway" : "scripted only" }; }

  @Get("api/setup")
  async setup() {
    const core = await connectCore(agentToken("harbor"));
    const tools = await core.tools();
    await core.close();
    return { tenants: SHIPPED, changes: Object.fromEntries(Object.entries(CHANGES).map(([k, v]) => [k, v.label])), tools, coreRecord: coreLookup("harbor", "HB100231") };
  }

  @Post("api/calls")
  start(@Body() body: unknown, @Req() req: Req_) {
    limit(visitor(req));
    const b = parse(startBody, body);
    return this.commands.execute(new StartCall({ ...b, change: "none", visitor: visitor(req), followUpSeconds: 8 }));
  }

  @Post("api/calls/:id/say")
  async say(@Param("id") id: string, @Body() body: unknown, @Req() req: Req_) {
    limit(visitor(req));
    return this.commands.execute(new MemberSpeaks(parse(caseId, id), parse(sayBody, body).text)).catch(notFound);
  }

  @Get("api/calls/:id")
  get(@Param("id") id: string) {
    return this.queries.execute(new GetCase(parse(caseId, id))).catch(notFound);
  }

  @Get("api/gate")
  gate(@Query("change") change: string = "none") {
    return gate(parse(changeName, change));
  }
}

function notFound(e: Error): never {
  if (/not found/i.test(e.message)) throw new NotFoundException("that call has expired; start a new one");
  throw e;
}

export async function createApp(client: Client): Promise<NestExpressApplication> {
  @Module({
    imports: [CqrsModule.forRoot()],
    controllers: [ApiController],
    providers: [{ provide: TEMPORAL, useValue: client }, StartCallHandler, MemberSpeaksHandler, GetCaseHandler],
  })
  class AppModule {}
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ["error", "warn"] });
  app.useStaticAssets(path.join(__dirname, "../../../public"));
  return app;
}
