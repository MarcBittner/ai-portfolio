import { randomUUID } from "node:crypto";
import { status } from "@grpc/grpc-js";
import { bodyParser } from "@koa/bodyparser";
import Router from "@koa/router";
import Koa from "koa";
import serve from "koa-static";
import { z } from "zod";
import { applyAnswers } from "../shared/answers";
import { isDate } from "../shared/dates";
import { newItems, oldItems } from "../shared/items";
import { answer, oldApplication, type NewApplication, type OldApplication } from "../shared/model";
import { readPasted } from "../shared/paste";
import { partnerOf, TODAY } from "../shared/partners";
import { Accounts, CallFailed } from "./clients";
import { moveOne, rowOf, type Outcome } from "./cutover";
import { contracts, startServices } from "./services";
import { Workspaces } from "./workspaces";

class HttpError extends Error {
  constructor(readonly status: number, message: string, readonly details?: string[]) {
    super(message);
  }
}

function httpOf(error: unknown): HttpError {
  if (error instanceof HttpError) return error;
  if (error instanceof CallFailed) {
    if (error.outcomeUnknown) return new HttpError(424, "The account service did not answer in time. Try again.");
    const code = { [status.NOT_FOUND]: 404, [status.INVALID_ARGUMENT]: 422, [status.ABORTED]: 409, [status.FAILED_PRECONDITION]: 409, [status.ALREADY_EXISTS]: 409 }[error.code as number];
    if (code) return new HttpError(code, error.message);
  }
  const given = (error as { status?: number }).status;
  if (given === 413) return new HttpError(413, "That is too large. 64 KB is the limit.");
  if (given === 400) return new HttpError(400, "The request is not valid JSON.");
  console.error(error);
  return new HttpError(500, "Something went wrong on the server.");
}

function read<S extends z.ZodType>(schema: S, value: unknown): z.infer<S> {
  const result = schema.safeParse(value);
  if (result.success) return result.data;
  const issue = result.error.issues[0]!;
  throw new HttpError(422, `${issue.path.join(".") || "request"}: ${issue.message}`);
}

const moveRequest = z.object({
  rehearsal: z.enum(["none", "customer-saves", "answer-lost"]).default("none"),
  items: z.array(z.object({ id: z.string().max(60), revision: z.number().int().positive() })).min(1).max(40),
});

const oldAction = z.discriminatedUnion("action", [
  z.object({
    action: z.literal("save"),
    legal_name: oldApplication.shape.legal_name,
    address: z.string().trim().max(200),
    people: z.array(z.object({ id: z.string(), full_name: z.string().trim().min(1).max(120), ownership_percent: z.number().int().min(0).max(100), is_signer: z.boolean() })).max(12),
  }),
  z.object({ action: z.literal("check"), person: z.string() }),
  z.object({ action: z.literal("sign"), person: z.string() }),
  z.object({ action: z.literal("submit") }),
]);

function actOnOld(app: OldApplication, request: z.infer<typeof oldAction>): OldApplication {
  if (app.status === "SUBMITTED") throw new HttpError(409, "This application is already submitted.");
  switch (request.action) {
    case "save":
      return {
        ...app,
        legal_name: request.legal_name,
        address: request.address,
        people: app.people.map((person) => ({ ...person, ...request.people.find((each) => each.id === person.id) })),
      };
    case "check": {
      const person = app.people.find((each) => each.id === request.person);
      if (!person || person.check) throw new HttpError(409, "The old form does not ask for this check.");
      const check = {
        reference: `chk-${app.id}-${person.id}`,
        status: "APPROVED" as const,
        checked_name: person.full_name,
        checked_date_of_birth: person.date_of_birth,
        checked_home_address: person.home_address,
        finished_on: TODAY,
      };
      return { ...app, people: app.people.map((each) => (each === person ? { ...person, check } : each)) };
    }
    case "sign": {
      if (!app.people.some((each) => each.id === request.person && each.is_signer)) throw new HttpError(422, "Only a signer can sign.");
      return { ...app, agreement: { version: "2026-04", signed_by: request.person, signed_on: TODAY, legal_name: app.legal_name } };
    }
    case "submit":
      if (oldItems(app).length) throw new HttpError(409, `Still open: ${oldItems(app).map((item) => item.label).join(", ")}.`);
      return { ...app, status: "SUBMITTED" };
  }
}

export interface Options {
  webRoot?: string;
  /** How long one call to an account service may take. */
  deadlineMs?: number;
}

export async function createApp({ webRoot, deadlineMs = 700 }: Options = {}) {
  const workspaces = new Workspaces();
  const services = await startServices(workspaces, deadlineMs + 500);
  const accounts = new Accounts(services.target, deadlineMs);
  const boot = randomUUID();
  const router = new Router();
  const app = new Koa();

  app.use(async (ctx, next) => {
    ctx.set({
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "same-origin",
      "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'",
    });
    try {
      await next();
    } catch (error) {
      const known = httpOf(error);
      ctx.status = known.status;
      ctx.body = { error: known.message, details: known.details };
    }
  });

  router.get("/health", (ctx) => {
    ctx.body = { status: "ok" };
  });
  for (const version of ["v1", "v2"] as const)
    router.get(`/contracts/${version}`, (ctx) => {
      ctx.type = "text/plain; charset=utf-8";
      ctx.body = contracts.text[version];
    });

  const workspaceOf = (ctx: Koa.Context) => {
    const id = ctx.get("x-workspace");
    if (!/^[A-Za-z0-9-]{8,64}$/.test(id)) throw new HttpError(422, "The x-workspace header is missing.");
    return id;
  };
  const partnerFrom = (id: unknown) => {
    const partner = partnerOf(String(id));
    if (!partner) throw new HttpError(422, "There is no such partner.");
    return partner;
  };

  router.get("/api/plan", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const partner = partnerFrom(ctx.query.partner);
    const closes = String(ctx.query.closes ?? partner.oldFormCloses);
    if (!isDate(closes) || closes < TODAY) throw new HttpError(422, `Give a closing date from ${TODAY} on.`);
    const list = await accounts.listOld(workspace, partner.id);
    ctx.body = { boot, rows: await Promise.all(list.map((old) => rowOf(accounts, workspace, old, partner, closes))) };
  });

  router.post("/api/move", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const { items, rehearsal } = read(moveRequest, ctx.request.body);
    const outcomes: Outcome[] = [];
    // One after another: a failure touches one customer, never the batch.
    for (const [index, item] of items.entries())
      outcomes.push(await moveOne(accounts, workspace, item.id, item.revision, index === 0 ? rehearsal : "none"));
    ctx.body = { outcomes };
  });

  router.post("/api/applications", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const { partner, application } = read(z.object({ partner: z.string(), application: z.unknown() }), ctx.request.body);
    const result = readPasted(application, partnerFrom(partner).id, `own-${randomUUID().slice(0, 6)}`);
    if ("errors" in result) throw new HttpError(422, "This is not an application the old API could hold.", result.errors);
    ctx.status = 201;
    ctx.body = { id: (await accounts.addOld(workspace, result.app)).id };
  });

  router.post("/api/applications/:id/move-back", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const old = await accounts.getOld(workspace, ctx.params.id!);
    if (old.status !== "MOVED") throw new HttpError(409, "This application has not been moved.");
    await accounts.withdraw(workspace, old.moved_to);
    await accounts.reopen(workspace, old.id);
    ctx.body = { id: old.id };
  });

  router.post("/api/provider/callback", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const { reference, result } = read(z.object({ reference: z.string().max(60), result: z.enum(["APPROVED", "DECLINED"]) }), ctx.request.body);
    // The provider only knows the reference it was given, and may answer long after the application moved.
    const old = await accounts.findByCheck(workspace, reference);
    if (old.status === "LOCKED") throw new HttpError(409, "The application is being moved. Send the answer again shortly.");
    if (old.status === "MOVED") {
      const next = await accounts.getNew(workspace, old.moved_to);
      if (!next.checks.some((check) => check.reference === reference && check.status === "PENDING")) {
        ctx.body = { recorded: false, application: next.id };
        return;
      }
      const saved = await accounts.saveNew(
        workspace,
        {
          ...next,
          checks: next.checks.map((check) => (check.reference === reference ? { ...check, status: result, finished_on: TODAY } : check)),
          added: [...next.added, "the provider's answer"],
        },
        next.revision,
      );
      ctx.body = { recorded: true, application: saved.id };
      return;
    }
    const waiting = old.people.some((person) => person.check?.reference === reference && person.check.status === "PENDING");
    if (waiting)
      await accounts.saveOld(
        workspace,
        { ...old, people: old.people.map((person) => (person.check?.reference === reference ? { ...person, check: { ...person.check, status: result, finished_on: TODAY } } : person)) },
        old.revision,
      );
    ctx.body = { recorded: waiting, application: old.id };
  });

  router.post("/api/reset", (ctx) => {
    workspaces.reset(workspaceOf(ctx));
    ctx.body = { ok: true };
  });

  const customerView = async (workspace: string, id: string) => {
    const old = await accounts.getOld(workspace, id);
    if (old.status === "MOVED") return { form: "new" as const, partner: old.partner, app: await accounts.getNew(workspace, old.moved_to) };
    return { form: old.status === "LOCKED" ? ("paused" as const) : ("old" as const), partner: old.partner, app: old };
  };

  // The customer's link holds the old id and keeps working: the server decides which form it opens.
  router.get("/api/customer/:id", async (ctx) => {
    ctx.body = await customerView(workspaceOf(ctx), ctx.params.id!);
  });

  router.post("/api/customer/:id/old", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const { revision, ...rest } = read(z.looseObject({ revision: z.number().int() }), ctx.request.body);
    const action = read(oldAction, rest);
    const old = await accounts.getOld(workspace, ctx.params.id!);
    if (old.status === "LOCKED" || old.status === "MOVED" || old.revision !== revision) await accounts.saveOld(workspace, old, revision);
    await accounts.saveOld(workspace, { ...actOnOld(old, action), last_active_on: TODAY }, revision);
    ctx.body = await customerView(workspace, old.id);
  });

  router.post("/api/customer/:id/new", async (ctx) => {
    const workspace = workspaceOf(ctx);
    const request = read(z.object({ revision: z.number().int(), answers: z.array(answer).max(30), submit: z.boolean().default(false) }), ctx.request.body);
    const old = await accounts.getOld(workspace, ctx.params.id!);
    if (old.status !== "MOVED") throw new HttpError(409, "This application is not on the new form.");
    const current = await accounts.getNew(workspace, old.moved_to);
    if (current.revision !== request.revision) throw new HttpError(409, "This application was changed in another window.");
    const partner = partnerOf(current.partner)!;
    const result = applyAnswers(current, request.answers, partner);
    if ("error" in result) throw new HttpError(422, result.error);
    let next: NewApplication = result.app;
    if (request.submit) {
      const open = newItems(next, partner);
      if (open.length) throw new HttpError(409, `Still open: ${open.map((item) => item.label).join(", ")}.`);
      next = { ...next, status: "SUBMITTED" };
    }
    await accounts.saveNew(workspace, next, request.revision);
    ctx.body = await customerView(workspace, old.id);
  });

  app.use(bodyParser({ enableTypes: ["json"], jsonLimit: "64kb" }));
  app.use(router.routes());
  app.use((ctx, next) => {
    if (ctx.path.startsWith("/api/")) throw new HttpError(404, "There is nothing at this address.");
    return next();
  });
  if (webRoot) app.use(serve(webRoot, { extensions: ["html"] }));

  return { app, workspaces, stop: () => services.server.forceShutdown() };
}
