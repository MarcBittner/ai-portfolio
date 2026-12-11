import { BadRequestException, Body, Controller, Get, Header, HttpException, Inject, Injectable, Param, ParseIntPipe, PayloadTooLargeException, Post, Req, UnprocessableEntityException } from "@nestjs/common";
import type { Request } from "express";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { run as runEval } from "./evaluate";
import { diff } from "./hcl";
import * as llm from "./llm";
import * as model from "./model";
import { MergeQueue, QueueError } from "./queue";
import { draftFix, review, verify } from "./rules";
import { SAMPLES } from "./samples";
import { Attrs, BadPlan, Plan } from "./types";

@Injectable()
export class GateState {
  readonly queue = new MergeQueue();
  readonly audit: { at: string; approver: string; result: string }[] = [];

  constructor() {
    this.queue.seed();
  }
}

function checked(plan: unknown) {
  if (JSON.stringify(plan ?? null).length > 100_000) throw new PayloadTooLargeException("plan too large for this demo");
  try {
    return review(plan);
  } catch (exc) {
    if (exc instanceof BadPlan) throw new UnprocessableEntityException(exc.message);
    throw exc;
  }
}

function guard<T>(fn: () => T): T {
  try {
    return fn();
  } catch (exc) {
    if (exc instanceof BadPlan) throw new UnprocessableEntityException(exc.message);
    if (exc instanceof QueueError) throw new HttpException(exc.message, exc.code);
    throw exc;
  }
}

const visitor = (req: Request): string => req.ip ?? "";

const withDiff = (plan: Plan, result: Attrs): Attrs => (result.plan ? { ...result, diff: diff(plan, result.plan) } : result);

const INDEX = readFileSync(join(__dirname, "static", "index.html"), "utf8");

@Controller()
export class GateController {
  constructor(@Inject(GateState) private readonly state: GateState) {}

  @Get()
  @Header("content-type", "text/html; charset=utf-8")
  index(): string {
    return INDEX;
  }

  @Get("health")
  health() {
    return { status: "ok", llm_gateway: llm.configured() };
  }

  @Get("api/samples")
  samples() {
    return SAMPLES;
  }

  @Post("api/review")
  review(@Body() body: { plan: Plan }) {
    return checked(body?.plan);
  }

  @Post("api/fix")
  fix(@Body() body: { plan: Plan }) {
    checked(body?.plan);
    const edits = draftFix(body.plan);
    if (!Object.keys(edits).length) throw new HttpException("No safe code edit exists for this plan. A person has to change the approach.", 409);
    return withDiff(body.plan, { ...verify(body.plan, edits), edits, source: "drafted by code, re-checked by the gate" });
  }

  @Post("api/bad-fix")
  badFix(@Body() body: { plan: Plan }) {
    checked(body?.plan);
    const edits = draftFix(body.plan);
    const first = Object.keys(edits)[0];
    if (!first) throw new HttpException("No fix to tamper with on this plan.", 409);
    edits[first] = { ...edits[first], deletion_protection: false };
    return { ...verify(body.plan, edits), edits, source: "a deliberately bad proposal: the fix, plus deletion protection switched off" };
  }

  @Post("api/model-fix")
  async modelFix(@Body() body: { plan: Plan }, @Req() req: Request) {
    checked(body?.plan);
    return withDiff(body.plan, await model.propose(body.plan, visitor(req)));
  }

  @Post("api/note")
  async note(@Body() body: { plan: Plan }, @Req() req: Request) {
    checked(body?.plan);
    return model.note(body.plan, visitor(req));
  }

  @Post("api/approve")
  approve(@Body() body: { plan: Plan; approver?: string }) {
    const r = checked(body?.plan);
    const approver = typeof body.approver === "string" ? body.approver : "";
    let ok = false;
    let why: string;
    if (r.findings.length) why = `Refused: ${r.findings.length} problem(s) still open. A blocked plan cannot be approved.`;
    else if (!approver.trim()) why = "Refused: an approver name is required.";
    else {
      ok = true;
      why = "Approved to apply.";
    }
    this.state.audit.push({ at: new Date().toISOString().slice(11, 19) + " UTC", approver: approver.slice(0, 40), result: why });
    this.state.audit.splice(0, Math.max(0, this.state.audit.length - 20));
    return { approved: ok, message: why };
  }

  @Get("api/audit")
  audit() {
    return [...this.state.audit].reverse();
  }

  @Get("api/eval")
  eval() {
    return runEval();
  }

  @Get("api/queue")
  queue() {
    return this.state.queue.list();
  }

  @Post("api/queue/seed")
  seed() {
    this.state.queue.seed();
    return this.state.queue.list();
  }

  @Post("api/queue/enqueue")
  enqueue(@Body() body: { title?: string; author?: string; plan: Plan }) {
    if (body?.author !== undefined && body.author !== "human" && body.author !== "agent") throw new BadRequestException("author must be human or agent");
    checked(body?.plan);
    guard(() => this.state.queue.enqueue(String(body.title ?? ""), body.author === "human" ? "human" : "agent", body.plan));
    return this.state.queue.list();
  }

  @Post("api/queue/run")
  runQueue() {
    guard(() => this.state.queue.run());
    return this.state.queue.list();
  }

  @Post("api/queue/:id/amend")
  amend(@Param("id", ParseIntPipe) id: number) {
    guard(() => this.state.queue.amend(id));
    return this.state.queue.list();
  }

  @Post("api/queue/:id/merge")
  merge(@Param("id", ParseIntPipe) id: number, @Body() body: { approver?: string }) {
    guard(() => this.state.queue.merge(id, typeof body?.approver === "string" ? body.approver : ""));
    return this.state.queue.list();
  }
}
